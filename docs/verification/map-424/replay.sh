#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-424
s=tools/map-424
b=build/m424
base=0a1a8cd8c15744f1af44e295b0bddf10ed3b5886
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/tools/map-421:$PWD/tools/map-423:$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
baseline(){
    for i in {410..423}; do shasum -a 256 -c docs/verification/map-"$i"/outputs.sha256 || return 1; done
    python3 -B -c 'import numpy,rasterio,scipy,shapely,fiona,cv2,skimage,networkx'
}
if ! baseline >/dev/null; then
    stage=$(mktemp -d "$b/source.XXXXXX")
    git archive "$base" | tar -xf - -C "$stage"
    (cd "$stage" && docs/verification/map-423/replay.sh)
    for i in {410..423}; do
        mkdir -p build/m"$i"
        cp -R "$stage/build/m$i/." build/m"$i/"
    done
    baseline
fi
shasum -a 256 -c "$v/inputs.sha256"
python3 -B "$s/build.py" >"$b/build.txt"
python3 -B "$s/raster.py" >"$b/raster.txt"
shasum -a 256 -c "$v/outputs.sha256"
python3 -B "$s/verify.py" >"$b/verify.txt"
for file in build.txt raster.txt verify.txt audit.tsv; do diff -u "$v/$file" "$b/$file"; done
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18988 REQUIRE_424=1 REQUIRE_420=1 REQUIRE_419=1 LAN= REQUIRE_417=1 REQUIRE_418=1
node tools/map-416/serve.cjs >"$b/test-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$pid"
for i in 424 423 421 422 416; do
    node tools/map-"$i"/test.cjs >"$b/$i.txt"
    expected=$i
    if [[ "$i" == 416 ]]; then expected=420; fi
    if [[ "$i" == 422 ]]; then
        diff -u "$v/hydro.txt" "$b/$i.txt"
    else
        diff -u docs/verification/map-"$expected"/browser.txt "$b/$i.txt"
    fi
    cat "$b/$i.txt"
done
git diff --exit-code "$base" -- game
