#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-500
shasum -a 256 -c "$v/SHA256SUMS"
tools/map-500/build.sh
shasum -a 256 -c "$v/outputs.sha256"
# Run with port 8985 free in a separate checkout.
python3 -m http.server 8985 --directory build/m500/site --bind 127.0.0.1 >build/m500/server.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || :' EXIT
sleep 1
kill -0 "$pid"
node tools/map-500/test.cjs
