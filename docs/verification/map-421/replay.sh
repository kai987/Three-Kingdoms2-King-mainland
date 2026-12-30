#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
s=tools/map-421
v=docs/verification/map-421
b=build/m421
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
baseline(){
    for i in {410..420}; do shasum -a 256 -c docs/verification/map-"$i"/outputs.sha256 || return 1; done
    python3 -B -c 'import cv2,skimage,shapely,numpy,rasterio,scipy,fiona'
}
if ! baseline >/dev/null; then
    # Restore the historical compiler in isolation. Do not rewrite the live chart.
    stage=$(mktemp -d "$b/source.XXXXXX")
    git archive 9c7b9a927523b37fb55477af96c3cda74f170969 | tar -xf - -C "$stage"
    (cd "$stage" && docs/verification/map-420/replay.sh)
    for i in {410..420}; do
        mkdir -p build/m"$i"
        cp -R "$stage/build/m$i/." build/m"$i/"
    done
    baseline
fi
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
python3 -B "$s/gazetteer.py" >"$b/gazetteer.txt"
diff -u "$v/gazetteer.txt" "$b/gazetteer.txt"
python3 -B "$s/fetch.py"
cmp "$b/tiles.sha256" "$v/tiles.sha256"
node "$s/registry.cjs" >"$b/register.txt"
for stage in terrain water land package rasters verify; do
    python3 -B "$s/$stage.py" >"$b/$stage.txt"
    diff -u "$v/$stage.txt" "$b/$stage.txt"
done
diff -u "$v/register.txt" "$b/register.txt"
shasum -a 256 -c "$v/outputs.sha256"
export PORT=18975 REQUIRE_420=1 REQUIRE_419=1 LAN= REQUIRE_417=1 REQUIRE_418=1
node tools/map-416/serve.cjs >"$b/test-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$pid"
node tools/map-416/test.cjs >"$b/original.txt"
diff -u docs/verification/map-420/browser.txt "$b/original.txt"
node tools/map-421/test.cjs >"$b/browser.txt"
diff -u "$v/browser.txt" "$b/browser.txt"
cat "$b/verify.txt" "$b/browser.txt"
