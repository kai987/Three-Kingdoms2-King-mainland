#!/bin/sh
# Run at repository root after installing the usual Python and browser test packages.
set -eu
export NODE_PATH="$PWD/tools/browser-tests/node_modules" PYTHONPATH=source:game:tests
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
mkdir -p build/m221
for t in map_history map_geography map_extent map_boundaries map_bridges road_paths map_navigation capacity_ui preview_factions; do
    echo "test_remake_$t"
    node "tests/test_remake_$t.cjs"
done >build/m221/checks.log 2>&1
for t in test_remake_map_221 test_remake_route_transit.HistoricalTransitTests.test_pre_corridor_catalog_matches_authentic_save_without_changing_live_data \
    test_remake_commandery_history \
    test_remake_city_expansion \
    test_remake_frontier_chronology \
    test_remake_map_presentation \
    test_remake_battle_grid \
    test_remake_directional_deployment \
    test_remake_manual_deployment \
    test_remake_city_timeline \
    test_remake_route_corridors \
    test_remake_scenario_economy \
    test_remake_city_development; do
    echo "$t"
    python3 -B -m unittest "$t"
done >build/m221/recheck.log 2>&1
