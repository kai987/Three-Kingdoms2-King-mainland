#!/bin/sh
set -eu
b=build/grain-flow
mkdir -p "$b/tests"
GITHUB_SHA=8cc7f2e60151949d1e2e176e93de58deec83d7f5 python3 game/build_web.py --output "$b/site" >"$b/tests/web.json"
python3 -m http.server 8962 --bind 127.0.0.1 --directory "$b/site" >"$b/server.log" 2>&1 &
web=$!
trap 'kill "$web"' EXIT
TAX_URL=http://127.0.0.1:8962/ node tools/grain-flow/browser.cjs >"$b/tests/browser.txt" 2>&1
