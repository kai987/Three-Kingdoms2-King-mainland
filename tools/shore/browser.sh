#!/bin/bash
set -eu
mkdir -p build/shore
nice -n 15 python3 -I -S -B game/serve.py --port 8774 >build/shore/server.log 2>&1 &
game=$!
trap 'kill -TERM "$game" 2>/dev/null || true; wait "$game" 2>/dev/null || true' EXIT
for i in {1..50}; do
 kill -0 "$game"
 if curl -fsS -o /dev/null http://127.0.0.1:8774/ 2>/dev/null; then break; fi
 sleep 1
done
nice -n 15 node tools/shore/browser.cjs
