#!/bin/bash
set -eu
mkdir -p build/river-ink
nice -n 15 python3 -I -S -B game/serve.py --port 8775 >build/river-ink/server.log 2>&1 &
game=$!
trap 'kill -TERM "$game" 2>/dev/null || true; wait "$game" 2>/dev/null || true' EXIT
for i in {1..50}; do
 kill -0 "$game"
 if curl -fsS -o /dev/null http://127.0.0.1:8775/ 2>/dev/null; then break; fi
 sleep 1
done
nice -n 15 node tools/river-ink/browser.cjs
