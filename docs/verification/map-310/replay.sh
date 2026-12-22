#!/bin/bash
# Run from the repository root with project Python, web runtime and Playwright installed.
set -euo pipefail
b=build/m310
d=docs/verification/map-310
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONPATH=source:game:tests
old=38ecb60355bd88258bda544b9f9324bcd854d4e6
mkdir -p "$b/prior" build/road-study-5ccedb40/public
git archive "$old" 'game/*.js' game/index.html game/map-source/road-relief.zlib | tar -x -C "$b/prior"
if [[ ! -d "$b/base" ]]; then
  git worktree add --detach "$b/base-tree" "$old"
  (cd "$b/base-tree" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
  cp -R "$b/base-tree/build/web" "$b/base"
fi
python3 -B game/build_extent.py "$b" --fetch
python3 -B game/build_geography.py "$b" --check
python3 -B game/build_land_chart.py --extent "$b/extent.json" --check
python3 -B game/build_world_chart.py
python3 -B game/build_world_chart.py --check
node game/build_map_bridges.cjs --geographic --check
python3 -B game/build_canals.py --check
node game/render_extent.cjs "$b" --river-proof
node game/render_canals.cjs "$b"
python3 -B game/build_web.py
node docs/verification/district-seams/audit.cjs
node "$d/audit.cjs" >"$b/audit.json"
cmp "$b/audit.json" "$d/audit.json"
bash "$d/check.sh"
bash "$d/browser.sh"
# Reserve three free loopback ports for these paired checks.
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base" &
control=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
current=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/road-study-5ccedb40/public &
gallery=$!
trap 'kill "$control" "$current" "$gallery" 2>/dev/null || true' EXIT
node "$d/live.cjs" --base
node "$d/live.cjs"
node "$d/view.cjs"
python3 -B "$d/sources.py" > "$b/sources.json"
shasum -a 256 -c "$d/geometry.sha256" "$d/SHA256SUMS"
