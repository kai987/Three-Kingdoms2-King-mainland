#!/bin/bash
set -eu
export PYTHONPATH=source:tests
suites=(test_remake_{generated_officers,officers,civil_staff,civil_staff_campaign,officer_relations,faction_domestic,march_save_compat,hot_lookups,winter_forecast,transport_coordination,army_ration_budget,runtime_properties})
for backend in python rust; do
  echo "Backend $backend"
  for shard in 1 2 3 4 5 6; do
    MARCH_CORE_BACKEND=$backend "${PYTHON:-python3}" -B tools/ci/run_campaign_tests.py \
      --shard "$shard" --shards 6 --list-only > /dev/null
  done
  MARCH_CORE_BACKEND=$backend "${PYTHON:-python3}" -B -m unittest "${suites[@]}"
done
node tests/march_wasm_parity.cjs
