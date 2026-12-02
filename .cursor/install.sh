#!/usr/bin/env bash
set -euo pipefail

python3 -m pip install --user -r requirements.txt

if [ -f /agent/repos/daily-stock-report/requirements.txt ]; then
  python3 -m pip install --user -r /agent/repos/daily-stock-report/requirements.txt
fi
