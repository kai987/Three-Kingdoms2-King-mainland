#!/bin/bash
set -eu
mkdir -p build/m567
nice -n 17 python3 -I -S -B game/serve.py --port 8677 >build/m567/server.log 2>&1 &
game=$!
trap 'kill -TERM "$game" 2>/dev/null || true; wait "$game" 2>/dev/null || true' EXIT
for i in {1..50}; do
 kill -0 "$game"
 if curl -fsS -o /dev/null http://127.0.0.1:8677/ 2>/dev/null; then break; fi
 sleep 1
done
nice -n 17 node tools/map-567/browser.cjs "$@"
