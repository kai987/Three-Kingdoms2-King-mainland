#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-413
s=tools/map-413
b=build/m413
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
if ! shasum -a 256 -c docs/verification/map-410/outputs.sha256 >/dev/null ||
   ! shasum -a 256 -c docs/verification/map-412/outputs.sha256 >/dev/null; then
    docs/verification/map-412/replay.sh
fi
export PYTHONPATH="$PWD/$b/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
if ! python3 -B -c 'import numpy,scipy,cv2,skimage,shapely,rasterio
from skimage.graph import route_through_array
assert (numpy.__version__,scipy.__version__,cv2.__version__,skimage.__version__,shapely.__version__,rasterio.__version__)==("2.2.2","1.15.2","4.13.0","0.25.2","2.1.2","1.4.3")'; then
    python3 -m pip install --target "$b/packages" --upgrade --no-deps --only-binary=:all: -r tools/map-410/requirements.txt -r tools/map-412/requirements.txt shapely==2.1.2
fi
python3 -B "$s/fetch.py"
node "$s/banks.cjs"
python3 -B "$s/plan.py" >"$b/routes.txt"
diff -u "$v/routes.txt" "$b/routes.txt"
shasum -a 256 -c "$v/outputs.sha256"
python3 -B "$s/verify.py" >"$b/check.txt"
diff -u "$v/check.txt" "$b/check.txt"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18965 LAN=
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
