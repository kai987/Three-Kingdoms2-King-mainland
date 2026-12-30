#!/bin/bash
# From the checkout root with the 2.18 tools, full development branch history
# and local Chrome. Run only in a clean checkout. --passages rewrites one file.
set -euo pipefail
v=docs/verification/map-219
b=build/m219
mkdir -p "$b"
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
export RUSTUP_TOOLCHAIN=1.93.0
shasum -a 256 -c "$v/SHA256SUMS"
nice -n 14 python3 -B game/build_march_core.py --check
git diff --exit-code HEAD -- game/config/route-passages.json
nice -n 14 node game/build_map_bridges.cjs --passages
git diff --exit-code HEAD -- game/config/route-passages.json
git show 9fa45837ea2b2f578895886ac24b4ba16eb7f346:game/map-realms.js > "$b/baseline.cjs"
nice -n 13 python3 -B game/build_history.py --check > "$b/history.json"
MAP219_ORIGINAL="$PWD/$b/baseline.cjs" nice -n 13 node tests/test_remake_map_boundaries.cjs --json >"$b/measure.json"
nice -n 13 python3 -B game/build_campaigns.py --check > "$b/campaigns.log" 2>&1
for unit in map_history map_people map_realms map_topics map_navigation map_render_cache map_bridges road_paths route_geometry preview_factions map_geography map_extent; do
 nice -n 13 node "tests/test_remake_$unit.cjs" >"$b/$unit.log" 2>&1
 echo "$unit passed"
done
nice -n 13 node -r ./game/map-administration.js tests/test_remake_map_geography.cjs --json >"$b/geography.json"
nice -n 13 node -r ./game/map-administration.js tests/test_remake_map_extent.cjs >"$b/extent.json"
nice -n 13 python3 -B -m unittest -v test_remake_web_build.WebBuildBoundaries test_remake_route_render_source test_remake_route_transit test_remake_route_timing test_remake_march_save_compat >"$b/python.log" 2>&1
tail -5 "$b/python.log"
for name in history measure geography extent; do
 cmp "$b/$name.json" "$v/$name.json"
done
nice -n 14 python3 -B game/build_web.py
for mode in 0 1; do
 MAP219_STATIC="$mode" nice -n 12 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list \
  --config "$v/browser.config.mjs" --output "$b/chart"
done
nice -n 12 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list --config docs/verification/map-22/browser.config.mjs --output build/m219/regression --grep 'Map 2[.]1 realm|Map 2[.]4 track'
