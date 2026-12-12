#!/bin/bash
set -eu
export PYTHONPATH=source:tests
suites=(test_remake_{hot_lookups,battle_grid,troop_types,facilities,faction_domestic,route_hazards,regional_market,march_core,winter_forecast,winter_weather,winter_transport,allied_travel,transport_coordination,transport_infrastructure,supply_route_batch,transport_capacity,march_save_compat})
for backend in python rust; do
  echo "Backend $backend"
  MARCH_CORE_BACKEND="$backend" "${PYTHON:-python3}" -B -m unittest "${suites[@]}"
done
node tests/march_wasm_parity.cjs
