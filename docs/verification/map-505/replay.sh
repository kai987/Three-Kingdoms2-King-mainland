#!/bin/bash
# Run in a clean worktree with full history, from the repository root.
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-505
b=build/m505
mkdir -p "$b"
shasum -a 256 -c "$v/SHA256SUMS"
if ! shasum -a 256 -c "$v/inputs.sha256" >/dev/null 2>&1; then
    old="$PWD/$b/previous"
    git worktree add --detach "$old" 1a7b214ad1a592c66888a0e36ebeaf557a404bb8
    (cd "$old" && docs/verification/map-504/replay.sh)
    for i in {410..426} 500; do
        mkdir -p "build/m$i"
        cp -R "$old/build/m$i/." "build/m$i/"
    done
fi
shasum -a 256 -c "$v/inputs.sha256"
source tools/map-502/env.sh
if ! node -e "if(require('sharp').versions.sharp!=='0.35.6')process.exit(1)" 2>/dev/null; then
    npm install --prefix build/m426 --no-save sharp@0.35.6
fi
node tools/map-505/art.cjs | tee "$b/art.log"
node tools/map-505/emblems.cjs
tools/map-500-world/build.sh
tools/map-502/sync.sh
shasum -a 256 -c "$v/outputs.sha256"
shasum -a 256 -c "$v/raw.sha256"
cmp "$v/after.json" build/m501/after.json
cmp "$v/measure.log" build/m50w/measure.txt
cmp "$v/seams.tsv" build/m50w/seams.tsv
cmp "$v/art.log" "$b/art.log"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
if [[ ! -d tools/web-runtime/node_modules ]]; then npm ci --prefix tools/web-runtime --ignore-scripts; fi
tools/map-505/test.sh
tools/map-505/extra.sh
python3 -B game/build_web.py --output "$b/site"
export PORT=19005 GIS_PORT=19006
TK2_STATIC_TEST_PORT=$PORT node tests/browser_static_server.mjs "$b/site" >"$b/game.log" 2>&1 &
gamepid=$!
PORT=$GIS_PORT node tools/map-416/serve.cjs >"$b/atlas.log" 2>&1 &
atlaspid=$!
trap 'kill "$gamepid" "$atlaspid" 2>/dev/null || true' EXIT
sleep 1
kill -0 "$gamepid" "$atlaspid"
node tools/map-502/gis.cjs
node tools/map-505/live.cjs | tee "$b/new-live.log"
node tools/map-505/links.cjs
