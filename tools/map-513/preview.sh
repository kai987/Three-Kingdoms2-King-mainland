#!/bin/bash
# The gallery is local verification material. Only the game goes in the web build.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
z=build/m513
mkdir -p "$z"
python3 -B game/build_web.py --output build/m426/site
node tools/map-513/check-build.cjs
TK2_STATIC_TEST_PORT=8976 node tests/browser_static_server.mjs build/m426/site >"$z/game-server.log" 2>&1 &
game_pid=$!
python3 -B -m http.server 8977 --bind 127.0.0.1 --directory build/m503/public >"$z/art-server.log" 2>&1 &
art_pid=$!
trap 'kill "$game_pid" "$art_pid" 2>/dev/null || true' EXIT
for port in 8976 8977; do
  curl --silent --retry 5 --retry-connrefused "http://127.0.0.1:$port/" >/dev/null
done
node tools/map-513/live.cjs
