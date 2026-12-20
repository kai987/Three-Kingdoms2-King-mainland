#!/bin/sh
set -eu
prior=${1:-../map-222}
test "$(git -C "$prior" rev-parse HEAD)" = 5ba0ccfe567ad495e36d3175119c48b72617c065
v=docs/verification/map-223
mkdir -p build/m223
export RUSTUP_TOOLCHAIN=1.93.0 PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules" CARGO_BUILD_JOBS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -B game/build_history.py --check
nice -n 14 python3 -B -m unittest -v test_remake_southern_mission test_remake_events test_remake_frontier_chronology test_remake_scenario_economy.DatedScenarioEconomyTests.test_all_current_openings_have_dated_nonuniform_stocks_and_income test_remake_historical_campaigns.HistoricalCampaignTests.test_jiaozhou_chronicles_end_with_their_windows_and_preserve_strategy test_remake_map_221 test_remake_luzon_settlement test_remake_route_timing test_remake_route_corridors test_remake_historical_campaigns.HistoricalCampaignTests.test_remaining_historical_chapters_emit_once_without_scripted_outcomes test_remake_route_transit.HistoricalTransitTests.test_pre_corridor_catalog_matches_authentic_save_without_changing_live_data
for t in events map_history map_geography map_extent map_bridges road_paths route_geometry map_render_cache; do node "tests/test_remake_$t.cjs"; done
PYTHONPATH="$prior/source:$prior/game:$prior/tests" nice -n 14 python3 -B "$v/compare.py" old "$prior"
nice -n 14 python3 -B "$v/compare.py" new .
nice -n 14 python3 -B game/build_web.py
for static in 0 1; do MAP223_STATIC=$static node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list --config "$v/browser.config.mjs" --output build/m223/chart; done
