# 버스 도착 알림 시스템

경기버스 공공데이터 API(getBusArrivalListv2 v2)를 사용해 **용천3리입구 상행/하행** 정류장의 버스 도착 정보를 30초마다 조회하고, 5분 이내 도착 버스에 대해 텔레그램 알림을 보내는 시스템입니다.

## 주요 기능

- 두 정류장 동시 폴링 (240000251 상행, 240000250 하행)
- `flag == "RUN"` 인 운행 중인 버스만 처리
- `predictTimeSec1` 또는 `predictTimeSec2` 가 300초(5분) 이하일 때 알림
- 같은 버스(노선 + 순번)에 대한 중복 알림 방지 (`alerted` set 관리)
- 알림 메시지에 정류장명, 노선명, 목적지, 남은 시간, 현재 위치(몇 정류장 전) 포함
- .env에서 인증 정보 로드

## 설치 방법

```bash
# 1. 의존성 설치
pip install -r requirements.txt

# 2. .env 파일 생성 (아래 예시 참고)
```

## .env 파일 설정

프로젝트 루트에 `.env` 파일을 만들고 다음 내용을 채워주세요:

```env
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_CHAT_ID=1234567890
SERVICE_KEY=여기에_경기버스_공공데이터_서비스키_입력
```

> **서비스 키 발급**: [공공데이터포털](https://www.data.go.kr)에서 "경기버스정보" 또는 "버스도착정보" 검색 후 `getBusArrivalListv2` API 신청

## 실행 방법

```bash
python bus_alert.py
```

프로그램을 실행하면 즉시 한 번 조회한 후, 30초 간격으로 자동 폴링을 시작합니다.

종료하려면 `Ctrl + C` 를 누르세요.

## 알림 메시지 예시

```
🚌 버스 도착 알림

📍 정류장: 용천3리입구 상행
🚌 노선명: 5000
🎯 목적지: 상행 방면
⏰ 도착까지: 3분 45초
📍 현재 위치: 2번째 전 정류장
```

## 주의사항

- 공공데이터 API는 하루 호출 제한이 있을 수 있습니다. (서비스 키별 확인 필요)
- 텔레그램 봇을 만들고 채팅방에 봇을 초대해야 합니다. (chat_id는 봇에게 `/start` 후 getUpdates로 확인)
- 중복 알림 방지를 위해 `alerted` set을 사용하지만, 프로그램 재시작 시 초기화됩니다.

## 파일 구성

- `bus_alert.py` - 메인 스크립트
- `requirements.txt` - 의존성 목록
- `.env` - (직접 생성) 인증 정보
- `README.md` - 이 파일

## 의존성

- requests
- python-telegram-bot
- schedule
- python-dotenv
