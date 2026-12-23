#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-414
s=tools/map-414
b=build/m414
mkdir -p "$b/public" build/m413/public
shasum -a 256 -c "$v/SHA256SUMS"
if ! shasum -a 256 -c docs/verification/map-410/outputs.sha256 >/dev/null ||
   ! shasum -a 256 -c docs/verification/map-412/outputs.sha256 >/dev/null; then
    docs/verification/map-412/replay.sh
fi
export PYTHONPATH="$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
if ! python3 -B -c 'import numpy,scipy,cv2,skimage,shapely,rasterio
assert (numpy.__version__,scipy.__version__,cv2.__version__,skimage.__version__,shapely.__version__,rasterio.__version__)==("2.2.2","1.15.2","4.13.0","0.25.2","2.1.2","1.4.3")'; then
    python3 -m pip install --target build/m413/packages --upgrade --no-deps --only-binary=:all: -r tools/map-410/requirements.txt -r tools/map-412/requirements.txt shapely==2.1.2
fi
if ! shasum -a 256 -c docs/verification/map-413/outputs.sha256 >/dev/null; then
    python3 -B tools/map-413/fetch.py
    node tools/map-413/banks.cjs
    python3 -B tools/map-413/plan.py >build/m413/routes.txt
    diff -u docs/verification/map-413/routes.txt build/m413/routes.txt
fi
shasum -a 256 -c docs/verification/map-413/outputs.sha256
python3 -B tools/map-413/verify.py >"$b/baseline.txt"
diff -u docs/verification/map-413/check.txt "$b/baseline.txt"
python3 -B "$s/fetch.py"
node "$s/north.cjs"
python3 -B "$s/access.py" >"$b/results.txt"
diff -u "$v/results.txt" "$b/results.txt"
shasum -a 256 -c "$v/outputs.sha256"
python3 -B "$s/verify.py" >"$b/check.txt"
diff -u "$v/check.txt" "$b/check.txt"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
for version in 413 414; do
    export PORT=$((18552+version)) LAN= ATLAS_VERSION=$version
    node tools/map-413/serve.cjs >"$b/test-server-$version.log" &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true' EXIT
    for i in {1..50}; do
        kill -0 "$pid"
        if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
        sleep .1
    done
    kill -0 "$pid"
    node "tools/map-$version/test.cjs" >"$b/browser-$version.txt"
    diff -u "docs/verification/map-$version/browser.txt" "$b/browser-$version.txt"
    kill "$pid"
    trap - EXIT
done
cat "$b/check.txt" "$b/browser-414.txt"
