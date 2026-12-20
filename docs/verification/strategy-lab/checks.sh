#!/bin/sh
set -eu
# From the repository root, after the dependencies in docs/testing.md.
v=docs/verification/strategy-lab
mkdir -p build/lab
export NODE_PATH="$PWD/tools/browser-tests/node_modules" PYTHONPATH=source:game:tests
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
export RUSTUP_TOOLCHAIN=1.93.0
shasum -a 256 -c "$v/SHA256SUMS"
python3 -B -c 'from tools.ci.run_campaign_tests import load_registry;print(load_registry()[1])'
nice -n 15 python3 -B -m unittest -v \
  test_remake_epidemics test_remake_canals test_remake_refugees test_remake_grain_market \
  test_remake_regional_market test_remake_transport_coordination test_remake_linked_weather \
  test_remake_historical_disasters
nice -n 15 python3 -B -m unittest -v test_remake_map_221 test_remake_maritime test_remake_economy_v2 test_remake_city_development test_remake_winter_agriculture
nice -n 15 python3 -B -m unittest -v test_remake_strategy_lab
sh "$v/ai.sh"
for file in test-lab dialogue events app city-development map-people;do
  node --check "game/$file.js"
done
for t in capacity_ui events map_people map_render_cache economy_supply_events dialogue; do
  nice -n 14 node "tests/test_remake_$t.cjs"
done
nice -n 14 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 \
  --project=desktop-chromium --config "$v/lab.config.mjs" --output build/lab/chart
