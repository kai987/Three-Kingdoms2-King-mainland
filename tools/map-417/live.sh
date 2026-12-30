#!/bin/bash
set -euo pipefail
b=build/m417
export PORT=18969
TK2_STATIC_TEST_PORT=$PORT node tests/browser_static_server.mjs "${1:-$b/site}" >"$b/test-web.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/Three-Kingdoms2-King-mainland/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$pid"
sed "s@const dir='build/m412/'@const dir='build/m417/'@" tools/map-412/live.cjs >"$b/live.cjs"
node "$b/live.cjs" >"$b/live.txt"
