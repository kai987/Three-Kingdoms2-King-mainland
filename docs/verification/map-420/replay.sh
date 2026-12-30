#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
s=tools/map-420
v=docs/verification/map-420
b=build/m420
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
baseline(){
    for i in {410..419}; do shasum -a 256 -c docs/verification/map-"$i"/outputs.sha256 || return 1; done
    python3 -B -c 'import cv2,skimage,shapely,numpy,rasterio,scipy'
}
if ! baseline >/dev/null; then
    # Restore the historical compiler in isolation. Do not rewrite the live chart.
    stage=$(mktemp -d "$b/source.XXXXXX")
    git archive 4c71984c5e6468ab4e65e3cdad6a8c2942ff606d | tar -xf - -C "$stage"
    (cd "$stage" && docs/verification/map-419/replay.sh)
    for i in {410..419}; do
        mkdir -p build/m"$i"
        cp -R "$stage/build/m$i/." build/m"$i/"
    done
    baseline
fi
python3 -B "$s/build.py" >"$b/build.txt"
python3 -B "$s/verify.py" >"$b/check.txt"
for f in build check; do diff -u "$v/$f.txt" "$b/$f.txt"; done
shasum -a 256 -c "$v/outputs.sha256"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18974 REQUIRE_420=1 REQUIRE_419=1 LAN= REQUIRE_417=1 REQUIRE_418=1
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
