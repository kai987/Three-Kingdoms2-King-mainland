#!/bin/bash
set -eu
mkdir -p build/m558
nice -n 15 python3 -I -S -B game/serve.py --port 8612 >build/m558/check-server.log 2>&1 &
server=$!
trap 'kill -TERM "$server" 2>/dev/null || true; wait "$server" || true' EXIT
for i in {1..60}; do
  kill -0 "$server"
  if curl -fsS -o /dev/null http://127.0.0.1:8612/ 2>/dev/null; then break; fi
  sleep 1
done
nice -n 15 node tools/map-558/browser.cjs 'http://127.0.0.1:8612/#map5=border' "${1:-}"
