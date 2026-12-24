#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
v=docs/verification/map-508
t=tools/map-508
z=build/m508
mkdir -p "$z"
shasum -a 256 -c "$v/inputs.sha256"
python3 -B "$t/catalog.py"
python3 -B "$t/timeline.py"
if [ "${ENCODE_PNG:-0}" = 1 ]; then
  shasum -a 256 -c "$v/sources.sha256"
  node "$t/encode.cjs"
fi
python3 -B "$t/verify.py"
tools/map-507/test.sh
python3 -B -m unittest tests.test_remake_web_build
shasum -a 256 -c "$v/SHA256SUMS"
if [ "${LIVE:-0}" = 1 ]; then
  python3 -B game/build_web.py --output build/m426/site
  python3 -B "$t/preview.py"
  node "$t/check-preview.cjs"
  node "$t/live.cjs"
  python3 -B "$t/verify.py" "$z"
fi
