#!/bin/sh
set -eu
b=build/reserves
mkdir -p "$b/tests"
GITHUB_SHA=caebf50cd5c066f91e0f84c8a5dfb9677c2f4192 python3 game/build_web.py --output "$b/site" >"$b/tests/web.json"
python3 -m http.server 8959 --bind 127.0.0.1 --directory "$b/site" >"$b/server.log" 2>&1 &
web=$!
trap 'kill "$web"' EXIT
TEST_RESERVES=1 TAX_URL=http://127.0.0.1:8959/ node tools/fiscal/browser.cjs >"$b/tests/browser.txt" 2>&1
