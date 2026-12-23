#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-423
s=tools/map-423
b=build/m423
base=3b2cf418b9b04f6acb7cac302e7ff2918825026b
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/tools/map-421:$PWD/tools/map-423:$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
baseline(){
    for i in {410..422}; do shasum -a 256 -c docs/verification/map-"$i"/outputs.sha256 || return 1; done
    python3 -B -c 'import numpy,rasterio,scipy,shapely,fiona,cv2,skimage'
}
if ! baseline >/dev/null; then
    stage=$(mktemp -d "$b/source.XXXXXX")
    git archive "$base" | tar -xf - -C "$stage"
    (cd "$stage" && docs/verification/map-422/replay.sh)
    for i in {410..422}; do
        mkdir -p build/m"$i"
        cp -R "$stage/build/m$i/." build/m"$i/"
    done
    baseline
fi
if [[ ! -s build/m422/asia.zip ]]; then
    curl -fL --retry 3 https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip -o build/m422/asia.zip
fi
shasum -a 256 -c "$v/inputs.sha256"
unzip -oq build/m422/asia.zip 'HydroRIVERS_v10_as_shp/*' -d build/m422
python3 -B "$s/build.py" >"$b/build.txt"
diff -u "$v/build.txt" "$b/build.txt"
shasum -a 256 -c "$v/outputs.sha256"
python3 -B "$s/verify.py" >"$b/verify.txt"
for file in verify.txt matches.tsv; do diff -u "$v/$file" "$b/$file"; done
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18986 REQUIRE_420=1 REQUIRE_419=1 LAN= REQUIRE_417=1 REQUIRE_418=1
node tools/map-416/serve.cjs >"$b/test-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$pid"
for i in 423 421 422 416; do
    node tools/map-"$i"/test.cjs >"$b/$i.txt"
    expected=$i
    if [[ "$i" == 416 ]]; then expected=420; fi
    diff -u docs/verification/map-"$expected"/browser.txt "$b/$i.txt"
    cat "$b/$i.txt"
done
git diff --exit-code "$base" -- game
