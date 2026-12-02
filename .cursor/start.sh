#!/usr/bin/env bash
set -euo pipefail

cd /agent/repos/Okchun_busstop

if python3 -c 'import socket,sys; s=socket.create_connection(("127.0.0.1",5000),1); s.close()' >/dev/null 2>&1; then
  echo "bus viewer already listening on port 5000"
  exit 0
fi

echo "bus arrival viewer on http://0.0.0.0:5000"
exec python3 -m http.server 5000 --bind 0.0.0.0
