#!/bin/bash
set -eu
mkdir -p build/han-court
python3 -I -S -B game/serve.py --port 8796 >build/han-court/server.log 2>&1 &
game=$!
trap 'kill -TERM "$game" 2>/dev/null || true; wait "$game" 2>/dev/null || true' EXIT
for i in {1..50}; do
 kill -0 "$game"
 if curl -fsS -o /dev/null http://127.0.0.1:8796/ 2>/dev/null; then break; fi
 sleep 1
done
node tools/han-court/browser.cjs
