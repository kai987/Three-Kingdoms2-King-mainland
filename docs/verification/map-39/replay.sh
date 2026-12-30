#!/bin/bash
# Run from repository root with the pinned web runtime, Playwright and Chromium.
set -euo pipefail
b=build/m39
d=docs/verification/map-39
export PYTHONPATH=source:game:tests
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
mkdir -p "$b" build/road-study-5ccedb40/public
if [[ ! -d "$b/base" ]]; then
  git worktree add --detach "$b/base-tree" 6d0b8d6c869972f43fb7bdb94971be1e8312a1c4
  (cd "$b/base-tree" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
  cp -R "$b/base-tree/build/web" "$b/base"
fi
python3 -B game/build_extent.py "$b" --fetch
node game/render_extent.cjs "$b" --river-proof
node game/render_canals.cjs "$b"
node game/render_canals.cjs "$b" --check
cmp "$b/canal-wet.json" "$d/canal-wet.json"
python3 -B game/build_web.py
python3 -B game/build_geography.py "$b" --check
python3 -B game/build_land_chart.py --check
node game/build_map_bridges.cjs --geographic --check
bash "$d/check.sh"
bash docs/verification/map-37/browser.sh
# Three free loopback ports are required for the paired UI checks.
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base" &
old=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
current=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/road-study-5ccedb40/public &
gallery=$!
trap 'kill "$old" "$current" "$gallery" 2>/dev/null || true' EXIT
node "$d/capture.cjs" --base
node "$d/capture.cjs"
node "$d/stages.cjs"
node "$d/gallery.cjs"
shasum -a 256 -c "$d/geometry.sha256" "$d/SHA256SUMS"
# Run the separate existing world-chart diagnostic with bash "$d/world.sh".
