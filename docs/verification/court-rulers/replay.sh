#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
b=build/court-rulers
u=tools/court-rulers
mkdir -p "$b"
export PYTHONPATH=source:game:tests
export NODE_PATH="$PWD/$b/node_modules"
if ! node -e "if(require('sharp').versions.sharp!=='0.35.6') process.exit(1)" 2>/dev/null; then
  npm install --prefix "$b" --no-save sharp@0.35.6
fi
python3 -B "$u/roster.py" >"$b/roster.json"
node "$u/build.cjs"
node "$u/check.cjs"
shasum -a 256 -c docs/verification/court-rulers/SHA256SUMS
node tests/test_remake_loading_cover.cjs
node tests/test_remake_portraits.cjs
node tests/test_remake_civil_portraits.cjs
python3 -B -m unittest test_remake_web_build test_remake_portrait_static test_remake_civil_portrait_static test_remake_portraits
python3 -B game/build_web.py --output "$b/site"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
port=${PORT:-8992}
TK2_STATIC_TEST_PORT=$port node tests/browser_static_server.mjs "$b/site" >"$b/server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
url="http://127.0.0.1:$port/Three-Kingdoms2-King-mainland/"
curl --silent --retry 8 --retry-connrefused --fail "$url" >/dev/null
node "$u/browser.cjs" "$url"
