#!/bin/sh
set -eu
v=docs/verification/map-222
prior=${1:-../map-221}
test "$(git -C "$prior" rev-parse HEAD)" = 44191ba0b578991d9bbaf5b3e0f85a21cf01e516
mkdir -p build/m222
export RUSTUP_TOOLCHAIN=1.93.0 PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules" CARGO_BUILD_JOBS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -B game/build_march_core.py --check
PYTHONPATH="$prior"/source:"$prior"/game:"$prior"/tests nice -n 14 python3 -B docs/verification/map-222/verify.py old "$prior"
nice -n 14 python3 -B docs/verification/map-222/verify.py verify "$prior"
python3 -B "$v/itinerary.py"
nice -n 14 python3 -B -m unittest -v test_remake_southern_mission test_remake_events test_remake_frontier_chronology test_remake_scenario_economy.DatedScenarioEconomyTests.test_all_current_openings_have_dated_nonuniform_stocks_and_income test_remake_historical_campaigns.HistoricalCampaignTests.test_jiaozhou_chronicles_end_with_their_windows_and_preserve_strategy test_remake_map_221 test_remake_luzon_settlement test_remake_route_timing test_remake_route_corridors test_remake_historical_campaigns.HistoricalCampaignTests.test_remaining_historical_chapters_emit_once_without_scripted_outcomes test_remake_route_transit.HistoricalTransitTests.test_pre_corridor_catalog_matches_authentic_save_without_changing_live_data
for t in events map_history map_geography map_extent map_bridges road_paths route_geometry map_render_cache; do node "tests/test_remake_$t.cjs"; done
python3 -B game/build_canals.py --check
python3 -B game/build_campaigns.py --check
node game/build_map_bridges.cjs --geographic --check
python3 -B game/build_web.py
for static in 0 1; do MAP222_STATIC=$static node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list --config "$v/browser.config.mjs" --output build/m222/chart; done
