#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
d=docs/verification/map-400
shasum -a 256 -c "$d/SHA256SUMS"
node "$d/summary.cjs"
sh "$d/check.sh"
base=build/m400/recheck
python3 -B game/build_web.py --output "$base/site"
PORT=${PORT:-18941}
export PORT
TK2_STATIC_TEST_PORT="$PORT" node tests/browser_static_server.mjs "$base/site" >"$base/server.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
sleep 1
kill -0 "$server"
out=$(mktemp -d "$base/trace.XXXXXX")
OUT="$out/" FRAMES=48 node "$d/measure.cjs"
OUT="$out/" node "$d/interact.cjs"
node "$d/summary.cjs" "$out"
echo "$out"
