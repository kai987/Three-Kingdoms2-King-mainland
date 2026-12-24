#!/bin/bash
# Run in a clean checkout with full history. Never regenerate into the baseline checkout.
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-500-world
t=tools/map-500-world
b=build/m50w
baseline=b22deddd6f59861a6559b5e6ee8c445efae80469
survey=fa80bcfb6d1fd7b0203a08b92e604e7e733d9d1f
mkdir -p "$b"
shasum -a 256 -c "$v/SHA256SUMS"
shasum -a 256 -c "$v/outputs.sha256"
export NODE_PATH="$PWD/build/m426/node_modules:$PWD/build/m325/node_modules"
export PYTHONPATH="$PWD/source:$PWD/tools/map-421:$PWD/tools/map-423:$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
if ! node -e "if(require('sharp').versions.sharp!=='0.35.6')process.exit(1)" 2>/dev/null; then
    npm install --prefix build/m426 --no-save sharp@0.35.6
fi
if ! grep -E '  build/m(420|423|426)/' "$v/inputs.sha256" | shasum -a 256 -c - >/dev/null 2>&1; then
    stage=$(mktemp -d "$b/survey.XXXXXX")
    git archive "$survey" | tar -xf - -C "$stage"
    (cd "$stage" && docs/verification/map-426/replay.sh)
    for i in {410..426}; do
        mkdir -p build/m"$i"
        cp -R "$stage/build/m$i/." build/m"$i/"
    done
fi
if ! grep '  build/m500/' "$v/inputs.sha256" | shasum -a 256 -c - >/dev/null 2>&1; then
    stage=$(mktemp -d "$b/pilots.XXXXXX")
    git archive "$baseline" art/map-500 tools/map-500 game/assets/map-426 game/assets/court-inscription.woff game/assets/court-inscription-text.woff2 game/assets/map-river-boat.webp | tar -xf - -C "$stage"
    (cd "$stage" && tools/map-500/build.sh)
    mkdir -p build/m500
    cp -R "$stage/build/m500/." build/m500/
fi
shasum -a 256 -c "$v/inputs.sha256"
"$t/build.sh"
shasum -a 256 -c "$v/fields.sha256"
shasum -a 256 -c "$v/raw.sha256"
for name in exceptions.tsv seams.tsv survey.txt marsh.txt verify.txt; do diff -u "$v/$name" "$b/$name"; done
"$t/test.sh"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
if [[ ! -d tools/web-runtime/node_modules ]]; then npm ci --prefix tools/web-runtime --ignore-scripts; fi
python3 -B game/build_web.py --output "$b/site"
export PORT=18995
TK2_STATIC_TEST_PORT=$PORT node tests/browser_static_server.mjs "$b/site" >"$b/web-host.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || :' EXIT
sleep 1
kill -0 "$pid"
node "$t/live.cjs"
