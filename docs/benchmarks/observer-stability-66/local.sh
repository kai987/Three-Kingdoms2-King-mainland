#!/bin/bash
set -eu
export RUSTUP_TOOLCHAIN=1.93.0
export PYTHONPATH=source:tests
cargo fmt --manifest-path crates/march-core/Cargo.toml -- --check
cargo test --manifest-path crates/march-core/Cargo.toml --target-dir build/march-core-target --locked
python3 -B game/build_march_core.py --check
"${PYTHON:-python3}" -B tools/economy-balance/run_v3055_evidence_tests.py
suites=(test_remake_{browser_runtime,preview_transport,session_cache,view_transport,winter_transport,convoy_rescue,transport_safety,transport_infrastructure,city_development,treasures,generated_officers,officers,logistics,route_hazards,route_transit,hazard_marches,march_supply,logistics_v21,winter_weather,economic_dependencies,winter_agriculture,economy_v2,grain_market,grain_relief,faction_domestic,supply_route_batch,strategic_ai,logistics_v2,logistics_v212,node_refill_affordability,transport_coordination,winter_forecast,transport_capacity,transport_emergency,regional_market,strategic_granary,army_ration_budget,march_save_compat})
for backend in python rust; do
  echo "Backend $backend"
  MARCH_CORE_BACKEND=$backend "${PYTHON:-python3}" -B -m unittest "${suites[@]}"
done
node tests/march_wasm_parity.cjs
echo "Local checks completed"
