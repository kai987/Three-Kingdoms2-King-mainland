#!/usr/bin/env bash
set -eu
python3 -B -c "from tools.ci.run_campaign_tests import load_registry; print(load_registry()[1])"
cargo fmt --manifest-path crates/march-core/Cargo.toml --check
cargo test --manifest-path crates/march-core/Cargo.toml --locked
python3 game/build_march_core.py --check
python3 -B -m unittest test_remake_{engine_batches,supply_route_batch,transport_coordination,strategic_ai,ai_council,faction_domestic,diplomacy,domestic,winter_supply,relief35,seasonal_pay,economic_dependencies,hazard_marches,march_core}
node tests/march_wasm_parity.cjs
python3 -B -m unittest -v test_remake_ai_decisions
MARCH_CORE_BACKEND=python python3 -B -m unittest test_remake_{ai_council,faction_domestic,strategic_ai,engine_batches,supply_route_batch}
