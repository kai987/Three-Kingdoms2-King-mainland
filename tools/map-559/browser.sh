#!/bin/bash
set -eu
dir=build/m559/atlas
nice -n 15 python3 -I -S -B game/serve.py --port 8631 >"$dir/server.log" 2>&1 &
game=$!
nice -n 15 python3 -m http.server 8632 --bind 127.0.0.1 --directory build/m550/rivers/report >"$dir/survey.log" 2>&1 &
site=$!
trap 'kill -TERM "$game" "$site" 2>/dev/null || true; wait "$game" "$site" 2>/dev/null || true' EXIT
for i in {1..50}; do
 kill -0 "$game" "$site"
 if curl -fsS -o /dev/null http://127.0.0.1:8631/ 2>/dev/null; then break; fi
 sleep 1
done
nice -n 15 node tools/map-559/browser.cjs
