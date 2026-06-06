#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bus Arrival Alert System for Gyeonggi Bus
Polls two bus stops every 30 seconds using Gyeonggi Bus Public Data API (getBusArrivalListv2 v2).
"""

import os
import time
import requests
import schedule
from dotenv import load_dotenv
from datetime import datetime, timedelta

# Load .env
load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
SERVICE_KEY = os.getenv("SERVICE_KEY")

if not all([TELEGRAM_TOKEN, CHAT_ID, SERVICE_KEY]):
    print("[ERROR] .env 파일에 TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, SERVICE_KEY 를 모두 설정하세요.")
    exit(1)

# Station configuration
STATIONS = {
    "240000251": {
        "name": "용천3리입구 상행",
        "direction": "상행"
    },
    "240000250": {
        "name": "용천3리입구 하행",
        "direction": "하행"
    }
}

alerted = {}  # key: f"{station_id}_{route_name}_{bus_index}" → datetime alerted at
ALERT_EXPIRY_MINUTES = 10

API_URL = "https://apis.data.go.kr/6410000/busarrivalservice/v2/getBusArrivalListv2"

def get_bus_arrivals(station_id):
    """Call getBusArrivalListv2 and return list of bus items.
    Supports both the msgBody/busArrivalList format (v2) and the older items/item format.
    """
    params = {
        "serviceKey": SERVICE_KEY,
        "stationId": station_id,
        "format": "json"
    }
    try:
        resp = requests.get(API_URL, params=params, timeout=15)
        if resp.status_code != 200:
            print(f"[API ERROR] stationId={station_id} HTTP {resp.status_code}: {resp.text[:200]}")
            return []
        data = resp.json()

        # Newer v2 format from portal sample
        response = data.get("response", {})
        if "msgBody" in response:
            bus_list = response["msgBody"].get("busArrivalList", [])
        else:
            # Older format fallback
            body = response.get("body", {})
            items = body.get("items", {}) or {}
            bus_list = items.get("item", [])

        if isinstance(bus_list, dict):
            bus_list = [bus_list]
        elif not isinstance(bus_list, list):
            bus_list = []

        return bus_list
    except Exception as e:
        print(f"[API ERROR] stationId={station_id}: {e}")
        return []

def send_telegram(message):
    """Send message to Telegram using Bot API"""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True
    }
    try:
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code != 200:
            print(f"[TELEGRAM ERROR] {r.text}")
    except Exception as e:
        print(f"[TELEGRAM ERROR] {e}")

def format_arrival_time(seconds):
    """Convert seconds to human readable 'X분 Y초'"""
    if seconds <= 0:
        return "곧 도착"
    m = seconds // 60
    s = seconds % 60
    if m > 0:
        return f"{m}분 {s}초"
    return f"{s}초"

def check_buses():
    """Poll all stations and send alerts if needed"""
    global alerted
    now = datetime.now()
    # Expire alerted entries older than ALERT_EXPIRY_MINUTES
    alerted = {k: v for k, v in alerted.items() if now - v < timedelta(minutes=ALERT_EXPIRY_MINUTES)}

    print(f"[{time.strftime('%H:%M:%S')}] 폴링 중...")

    for station_id, info in STATIONS.items():
        items = get_bus_arrivals(station_id)
        station_name = info["name"]
        direction = info["direction"]

        for item in items:
            route_name = str(item.get("routeName", "")).strip()
            flag = str(item.get("flag", "")).upper()

            if flag not in ("RUN", "PASS") or not route_name:
                continue

            # Check up to two upcoming buses.
            # predictTimeSec* = seconds, predictTime* = minutes (common in this API)
            for i in (1, 2):
                sec_val = item.get(f"predictTimeSec{i}")
                min_val = item.get(f"predictTime{i}")

                predict = 0
                if sec_val:
                    try:
                        predict = int(sec_val)
                    except (ValueError, TypeError):
                        predict = 0
                if predict <= 0 and min_val:
                    try:
                        predict = int(min_val) * 60   # minutes → seconds
                    except (ValueError, TypeError):
                        predict = 0

                loc = item.get(f"locationNo{i}", "?")

                if not (0 < predict <= 300):
                    continue

                key = f"{station_id}_{route_name}_{i}"

                if key not in alerted:
                    # Build alert message
                    time_str = format_arrival_time(predict)
                    dest = item.get("routeDestName") or (f"{direction} 방면" if direction else "알 수 없음")

                    message = (
                        "🚌 *버스 도착 알림*\n\n"
                        f"📍 *정류장*: {station_name}\n"
                        f"🚌 *노선명*: {route_name}\n"
                        f"🎯 *목적지*: {dest}\n"
                        f"⏰ *도착까지*: {time_str}\n"
                        f"📍 *현재 위치*: {loc}번째 전 정류장"
                    )

                    send_telegram(message)
                    print(f"[ALERT] {station_name} | {route_name} | {time_str}")
                    alerted[key] = now

def main():
    print("=" * 55)
    print("버스 도착 알림 시스템 시작")
    print(f"대상 정류장: {', '.join(s['name'] for s in STATIONS.values())}")
    print("조회 주기: 30초")
    print("알림 조건: predictTimeSec <= 300초 (5분)")
    print("중복 방지: alerted set 사용")
    print("=" * 55)

    # Initial run
    check_buses()

    # Schedule recurring job
    schedule.every(30).seconds.do(check_buses)

    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n프로그램을 종료합니다.")

if __name__ == "__main__":
    import sys
    if "--web" in sys.argv or "--serve" in sys.argv:
        # Optional web viewer mode (uses same get_bus_arrivals as the alerter)
        try:
            from flask import Flask, jsonify, send_from_directory
        except ImportError:
            print("[WEB] Flask가 설치되어 있지 않습니다. 다음 명령으로 설치하세요:")
            print("   pip install flask")
            print("그 후 다시 'python bus_alert.py --web' 로 실행하세요.")
            sys.exit(1)

        app = Flask(__name__, static_folder=None)

        @app.route("/")
        def serve_index():
            # Serve the beautiful standalone viewer
            return send_from_directory(".", "index.html")

        @app.route("/api/arrivals")
        def api_arrivals():
            """Return full unfiltered arrival data for all three stations (for the viewer)."""
            result = []
            for sid, info in STATIONS.items():
                items = get_bus_arrivals(sid) or []
                result.append({
                    "id": sid,
                    "name": info["name"],
                    "direction": info.get("direction", ""),
                    "buses": items
                })
            return jsonify({
                "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
                "stations": result
            })

        print("양평군 버스도착 정보 웹 서버 시작")
        print("브라우저에서 http://localhost:5000 을 여세요.")
        app.run(host="0.0.0.0", port=5000, debug=False)
    elif "--summary" in sys.argv:
        # Hourly full summary mode
        # KST = UTC+9, 발송 허용 시간: 05:00~20:00
        import datetime
        kst_hour = (datetime.datetime.utcnow().hour + 9) % 24
        if kst_hour >= 20 or kst_hour < 5:
            print(f"[SKIP] KST {kst_hour:02d}시 — 발송 제한 시간 (20:00~05:00)")
            sys.exit(0)
        now_str = time.strftime("%Y-%m-%d %H:%M")
        lines = [f"🕐 *{now_str} 버스 도착 현황*\n"]
        for station_id, info in STATIONS.items():
            items = get_bus_arrivals(station_id)
            buses = []
            for item in items:
                route = str(item.get("routeName", "")).strip()
                flag = str(item.get("flag", "")).upper()
                if not route or flag not in ("RUN", "PASS"):
                    continue
                sec1 = item.get("predictTimeSec1")
                min1 = item.get("predictTime1")
                predict = 0
                if sec1:
                    try: predict = int(sec1)
                    except: pass
                if predict <= 0 and min1:
                    try: predict = int(min1) * 60
                    except: pass
                if predict <= 0:
                    continue
                dest = str(item.get("routeDestName", "")).strip()
                loc = item.get("locationNo1", "?")
                buses.append((predict, route, dest, loc))
            buses.sort()
            lines.append(f"📍 *{info['name']}*")
            if buses:
                for predict, route, dest, loc in buses:
                    lines.append(f"  {route}번 → {dest} | {format_arrival_time(predict)} ({loc}번 전)")
            else:
                lines.append("  운행 정보 없음")
            lines.append("")
        message = "\n".join(lines)
        # Telegram 4096자 제한 대응
        if len(message) > 4096:
            message = message[:4090] + "\n..."
        send_telegram(message)
        print("정시 현황 발송 완료")

    elif "--ci" in sys.argv:
        # GitHub Actions mode: poll every 30s for 290s (fits inside a 5-min cron window)
        print("GitHub Actions CI 모드 시작 (290초간 30초 간격 폴링)")
        end_time = time.time() + 590
        check_buses()
        while time.time() < end_time:
            time.sleep(30)
            check_buses()
        print("CI 폴링 종료")
    else:
        main()
