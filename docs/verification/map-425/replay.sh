#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-425
s=tools/map-425
b=build/m425
base=c8ec2aecacc76c78ae61727d526e5bdf2e751daa
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/tools/map-421:$PWD/tools/map-423:$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
baseline(){
    for i in {410..424}; do shasum -a 256 -c docs/verification/map-"$i"/outputs.sha256 || return 1; done
    python3 -B -c 'import numpy,rasterio,scipy,shapely,fiona,cv2,skimage,networkx'
}
if ! baseline >/dev/null; then
    stage=$(mktemp -d "$b/source.XXXXXX")
    git archive "$base" | tar -xf - -C "$stage"
    (cd "$stage" && docs/verification/map-424/replay.sh)
    for i in {410..424}; do
        mkdir -p build/m"$i"
        cp -R "$stage/build/m$i/." build/m"$i/"
    done
    baseline
fi
shasum -a 256 -c "$v/inputs.sha256"
python3 -B "$s/build.py" >"$b/build.txt"
python3 -B "$s/coast.py" >"$b/coast.txt"
shasum -a 256 -c "$v/outputs.sha256"
python3 -B tools/map-424/verify.py --continuous >"$b/verify.txt"
python3 -B "$s/verify.py" >"$b/sections.txt"
for file in build.txt coast.txt verify.txt sections.txt audit.tsv widths.tsv segments.tsv; do diff -u "$v/$file" "$b/$file"; done
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18990 REQUIRE_425=1 REQUIRE_424=1 REQUIRE_420=1 REQUIRE_419=1 LAN= REQUIRE_417=1 REQUIRE_418=1
node tools/map-416/serve.cjs >"$b/test-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$pid"
for i in 425 424 423 421 422 416; do
    node tools/map-"$i"/test.cjs >"$b/$i.txt"
    expected=$i
    if [[ "$i" == 416 ]]; then expected=420; fi
    if [[ "$i" == 422 ]]; then
        diff -u docs/verification/map-424/hydro.txt "$b/$i.txt"
    else
        diff -u docs/verification/map-"$expected"/browser.txt "$b/$i.txt"
    fi
    cat "$b/$i.txt"
done
git diff --exit-code "$base" -- game
