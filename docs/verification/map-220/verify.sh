#!/bin/sh
# Run at the repository root with the pinned 2.17 tile/river caches in build/m220.
set -eu
v=docs/verification/map-220
b=build/m220
mkdir -p "$b"
export NODE_PATH="$PWD/tools/browser-tests/node_modules" PYTHONPATH=source:game:tests
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
export RUSTUP_TOOLCHAIN=1.93.0
shasum -a 256 -c "$v/SHA256SUMS"
nice -n 14 python3 -B game/build_march_core.py --check
nice -n 14 python3 -B game/build_canals.py --check
nice -n 14 python3 -B game/build_geography.py "$b" --fetch --check
nice -n 14 node game/build_map_bridges.cjs --geographic --check >"$b/bridges.log"
nice -n 14 python3 -B "$v/audit.py" >"$b/audit.json"
cmp "$v/audit.json" "$b/audit.json"
nice -n 14 python3 -B "$v/openings.py" >"$b/openings.json"
cmp "$v/openings.json" "$b/openings.json"
for unit in events map_extent map_geography map_history map_navigation map_people map_realms map_topics map_render_cache map_terrain map_bridges route_geometry road_paths preview_factions; do
 nice -n 14 node "tests/test_remake_$unit.cjs" >"$b/$unit.log"
 echo "$unit OK"
done
nice -n 14 node tests/test_remake_map_boundaries.cjs --json >"$b/boundaries.json"
nice -n 14 node -r ./game/map-administration.js tests/test_remake_map_geography.cjs --json >"$b/geography.json"
nice -n 14 node -r ./game/map-administration.js tests/test_remake_map_extent.cjs >"$b/extent-report.json"
nice -n 14 python3 -B -m unittest -v test_remake_canals test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries test_remake_historical_campaigns.HistoricalCampaignTests.test_canal_openings_are_one_shot_chronicles test_remake_historical_campaigns.HistoricalCampaignTests.test_canal_actual_dates test_remake_historical_campaigns.HistoricalCampaignTests.test_remaining_historical_chapters_emit_once_without_scripted_outcomes test_remake_maritime test_remake_route_transit test_remake_river_routes test_remake_march_save_compat test_remake_route_timing test_remake_route_render_source test_remake_terrain_art
nice -n 14 python3 -B game/build_web.py
for static in 0 1; do
 MAP220_STATIC=$static nice -n 12 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list --config "$v/browser.config.mjs" --output "$b/chart"
done
