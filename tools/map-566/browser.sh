#!/bin/bash
set -eu
mkdir -p build/m566
nice -n 15 python3 -I -S -B game/serve.py --port 8666 >build/m566/server.log 2>&1 &
game=$!
trap 'kill -TERM "$game" 2>/dev/null || true; wait "$game" 2>/dev/null || true' EXIT
for i in {1..50}; do
 kill -0 "$game"
 if curl -fsS -o /dev/null http://127.0.0.1:8666/ 2>/dev/null; then break; fi
 sleep 1
done
nice -n 15 node tools/map-566/browser.cjs
