#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-416
s=tools/map-416
b=build/m416
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
if ! shasum -a 256 -c docs/verification/map-411/outputs.sha256 >/dev/null; then
    docs/verification/map-411/replay.sh
fi
if ! shasum -a 256 -c docs/verification/map-413/outputs.sha256 >/dev/null ||
   ! shasum -a 256 -c docs/verification/map-414/outputs.sha256 >/dev/null ||
   ! python3 -B -c 'import numpy,rasterio,cv2,scipy,skimage,shapely'; then
    docs/verification/map-414/replay.sh
fi
if ! shasum -a 256 -c docs/verification/map-415/outputs.sha256 >/dev/null ||
   ! shasum -a 256 -c docs/verification/map-412/outputs.sha256 >/dev/null ||
   ! shasum -a 256 -c docs/verification/map-410/outputs.sha256 >/dev/null; then
    docs/verification/map-415/replay.sh
fi
for id in {410..415}; do shasum -a 256 -c docs/verification/map-"$id"/outputs.sha256; done
node "$s/registry.cjs" >"$b/registry.txt"
python3 -B "$s/build.py" >"$b/results.txt"
python3 -B "$s/verify.py" >"$b/check.txt"
for f in registry results check unmatched; do diff -u "$v/$f.txt" "$b/$f.txt"; done
shasum -a 256 -c "$v/outputs.sha256"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18968 LAN=
node "$s/serve.cjs" >"$b/test-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$pid"
node "$s/test.cjs" >"$b/browser.txt"
diff -u "$v/browser.txt" "$b/browser.txt"
cat "$b/check.txt" "$b/browser.txt"
