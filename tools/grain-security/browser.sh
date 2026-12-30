#!/bin/sh
set -eu
b=build/grain-security
mkdir -p "$b/tests"
GITHUB_SHA=9eb371c033a5e3fe48304addb99f4e2108e7dba2 python3 game/build_web.py --output "$b/site" >"$b/tests/web.json"
python3 -m http.server 8973 --bind 127.0.0.1 --directory "$b/site" >"$b/server.log" 2>&1 &
web=$!
trap 'kill "$web"' EXIT
TAX_URL=http://127.0.0.1:8973/ node tools/grain-security/browser.cjs >"$b/tests/browser.txt" 2>&1
