#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
s=tools/map-411
v=docs/verification/map-411
b=build/m411
shasum -a 256 -c "$v/SHA256SUMS"
if ! shasum -a 256 -c docs/verification/map-410/outputs.sha256 >/dev/null; then
  docs/verification/map-410/replay.sh
fi
mkdir -p "$b/public"
export PYTHONPATH="$PWD/build/m410/packages:$PWD/$b/packages"
if ! python3 -B -c 'import rasterio,scipy,numpy,fiona,shapely
assert (rasterio.__version__,scipy.__version__,numpy.__version__,fiona.__version__,shapely.__version__)==("1.4.3","1.15.2","2.2.2","1.10.1","2.1.2")'; then
  python3 -m pip install --target "$b/packages" --upgrade --only-binary=:all: --no-deps -r "$s/requirements.txt" -r tools/map-410/requirements.txt
fi
python3 -B "$s/profile.py" >"$b/profile.txt"
diff -u "$v/profile.txt" "$b/profile.txt"
python3 -B "$s/build.py" >"$b/results.txt"
diff -u "$v/results.txt" "$b/results.txt"
python3 -B "$s/check.py" >"$b/check.txt"
diff -u "$v/check.txt" "$b/check.txt"
node "$s/assemble.cjs"
shasum -a 256 -c "$v/outputs.sha256"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then
  npm ci --prefix tools/browser-tests
fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18963 LAN=
node "$b/public/serve.cjs" >"$b/replay-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
  kill -0 "$pid"
  if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
  sleep 0.1
done
kill -0 "$pid"
node "$s/test.cjs" | tee "$b/browser.txt"
diff -u "$v/browser.txt" "$b/browser.txt"
