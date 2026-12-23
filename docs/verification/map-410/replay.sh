#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-410
s=tools/map-410
b=build/m410
shasum -a 256 -c "$v/SHA256SUMS"
mkdir -p "$b/public"
export PYTHONPATH="$PWD/$b/packages"
export NODE_PATH="$PWD/$b/node_modules:$PWD/build/m325/node_modules"
if ! python3 -B -c 'from importlib.metadata import version
import sys
for row in open(sys.argv[1]):
    key,expected=row.strip().split("==")
    assert version(key)==expected' "$s/requirements.txt"; then
    python3 -m pip install --target "$b/packages" --upgrade --no-deps --only-binary=:all: -r "$s/requirements.txt"
fi
if ! node -e "process.exit(require('sharp').versions.sharp==='0.35.6'?0:1)"; then
    npm install --prefix "$b" --no-save sharp@0.35.6
fi
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then
    npm ci --prefix tools/browser-tests
fi
tools/browser-tests/node_modules/.bin/playwright install chromium
node "$s/network.cjs"
python3 -B "$s/download.py"
python3 -B "$s/verify_source.py" >"$b/recheck.txt"
diff -u "$v/objects.txt" "$b/recheck.txt"
python3 -B "$s/terrain.py"
diff -u "$v/stats.json" "$b/stats.json"
python3 -B "$s/check.py"
shasum -a 256 -c "$v/outputs.sha256"
export PORT=18962 LAN=
node "$s/serve.cjs" >"$b/replay-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
    sleep 0.1
done
kill -0 "$pid"
node "$s/test.cjs"
