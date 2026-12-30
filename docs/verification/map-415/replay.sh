#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-415
s=tools/map-415
b=build/m415
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/$b/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
if ! shasum -a 256 -c docs/verification/map-414/outputs.sha256 >/dev/null ||
   ! shasum -a 256 -c docs/verification/map-412/outputs.sha256 >/dev/null ||
   ! shasum -a 256 -c docs/verification/map-410/outputs.sha256 >/dev/null ||
   ! python3 -B -c 'import numpy,rasterio,cv2,scipy,skimage,shapely'; then
    docs/verification/map-414/replay.sh
fi
if ! python3 -B -c 'import fiona; assert fiona.__version__=="1.10.1"'; then
    python3 -m pip install --target "$b/packages" --upgrade --no-deps --only-binary=:all: -r tools/map-411/requirements.txt
fi
shasum -a 256 -c docs/verification/map-414/outputs.sha256
for part in build package verify; do
    case "$part" in
        build) file=results ;;
        package) file=package ;;
        verify) file=check ;;
    esac
    python3 -B "$s/$part.py" >"$b/$file.txt"
    diff -u "$v/$file.txt" "$b/$file.txt"
done
shasum -a 256 -c "$v/outputs.sha256"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18967 LAN=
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
