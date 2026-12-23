#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-412
b=build/m412
s=tools/map-412
mkdir -p "$b" build/m410/public
shasum -a 256 -c "$v/SHA256SUMS"
export NODE_PATH="$PWD/$b/node_modules:$PWD/build/m325/node_modules"
export PYTHONPATH="$PWD/$b/packages:$PWD/build/m410/packages"
if ! node -e "process.exit(require('sharp').versions.sharp==='0.35.6'?0:1)"; then
    npm install --prefix "$b" --no-save sharp@0.35.6
fi
if ! python3 -B -c 'import numpy,scipy,cv2,rasterio,skimage
from skimage.graph import route_through_array
assert (numpy.__version__,scipy.__version__,cv2.__version__,rasterio.__version__,skimage.__version__)==("2.2.2","1.15.2","4.13.0","1.4.3","0.25.2")'; then
    python3 -m pip install --target "$b/packages" --upgrade --only-binary=:all: --no-deps -r tools/map-410/requirements.txt -r "$s/requirements.txt"
fi
# Rebuild the original public terrain, checking its frozen output hashes.
# The 4.12 bridge painter accepts an optional local shoreline. Do not
# replace the old revision's source manifest with the new painter hash.
if ! shasum -a 256 -c docs/verification/map-410/outputs.sha256 >/dev/null; then
    node tools/map-410/network.cjs
    python3 -B tools/map-410/download.py
    python3 -B tools/map-410/verify_source.py >"$b/objects.txt"
    diff -u docs/verification/map-410/objects.txt "$b/objects.txt"
    python3 -B tools/map-410/terrain.py
    python3 -B tools/map-410/check.py
fi
shasum -a 256 -c docs/verification/map-410/outputs.sha256
node game/render_estuaries.cjs
python3 -B "$s/chart.py" >"$b/chart.txt"
node "$s/terrain.cjs"
node "$s/audit.cjs" >"$b/audit.txt"
for f in chart.txt audit.txt lanes.json; do diff -u "$v/$f" "$b/$f"; done
shasum -a 256 -c "$v/outputs.sha256"
"$v/regression.sh"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
site=$(mktemp -d "$b/site.XXXXXX")
python3 -B game/build_web.py --output "$site"
export PORT=18964
TK2_STATIC_TEST_PORT=$PORT node tests/browser_static_server.mjs "$site" >"$b/replay-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/Three-Kingdoms2-King-mainland/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$pid"
node "$s/live.cjs" >"$b/browser.txt"
diff -u "$v/browser.txt" "$b/browser.txt"
