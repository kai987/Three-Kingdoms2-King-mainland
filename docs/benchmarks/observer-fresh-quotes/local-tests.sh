#!/bin/bash
set -eu
export PYTHONPATH=source:tests
suites=(test_remake_{supply_route_batch,logistics_v2,transport_coordination,winter_forecast,winter_transport,winter_weather,regional_market,transport_capacity,transport_emergency,transport_infrastructure,grain_recovery,strategic_granary,route_hazards,army_ration_budget,march_save_compat})
for backend in python rust; do
  echo "Backend $backend"
  for shard in 1 2 3 4 5 6; do
    MARCH_CORE_BACKEND=$backend "${PYTHON:-python3}" -B tools/ci/run_campaign_tests.py \
      --shard "$shard" --shards 6 --list-only > /dev/null
  done
  MARCH_CORE_BACKEND=$backend "${PYTHON:-python3}" -B -m unittest "${suites[@]}"
done
node tests/march_wasm_parity.cjs
