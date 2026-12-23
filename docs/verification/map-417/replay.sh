#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
s=tools/map-417
v=docs/verification/map-417
b=build/m417
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
baseline(){
    for i in {410..416}; do shasum -a 256 -c docs/verification/map-"$i"/outputs.sha256 || return 1; done
    python3 -B -c 'import cv2,skimage,shapely,numpy,rasterio,scipy'
}
if ! baseline >/dev/null; then
    # Restore the historical compiler in isolation. Do not rewrite the live chart.
    stage=$(mktemp -d "$b/source.XXXXXX")
    git archive 4f7bf3ee4d69d7bd744447c2dfdef5f65751cf16 | tar -xf - -C "$stage"
    (cd "$stage" && docs/verification/map-416/replay.sh)
    for i in {410..416}; do
        mkdir -p build/m"$i"
        cp -R "$stage/build/m$i/." build/m"$i/"
    done
    baseline
fi
node "$s/sea.cjs" >"$b/sea.txt"
patch -s -o "$b/first.py" "$s/build.py" <"$v/first.patch"
python3 -B "$b/first.py" >"$b/first.txt"
python3 -B "$s/build.py" >"$b/roads.txt"
python3 -B "$s/verify.py" >"$b/check.txt"
for f in first sea roads check; do diff -u "$v/$f.txt" "$b/$f.txt"; done
shasum -a 256 -c "$v/outputs.sha256"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18970 LAN= REQUIRE_417=1
node tools/map-416/serve.cjs >"$b/test-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$pid"
node tools/map-416/test.cjs >"$b/browser.txt"
diff -u "$v/browser.txt" "$b/browser.txt"
cat "$b/check.txt" "$b/browser.txt"
if [[ ${1:-} == --gis-only ]]; then exit 0; fi
unset PORT
docs/verification/map-412/regression.sh >"$b/regression.log" 2>&1
sed -E 's/in [0-9.]+s$/in (elapsed)/' "$b/regression.log" >"$b/regression.txt"
diff -u "$v/regression.txt" "$b/regression.txt"
site=$(mktemp -d "$b/test-site.XXXXXX")
python3 -B game/build_web.py --output "$site"
bash "$s/live.sh" "$site"
diff -u "$v/live.txt" "$b/live.txt"
cat "$b/live.txt"
