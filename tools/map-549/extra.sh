#!/bin/sh
set -eu
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=1 CARGO_BUILD_JOBS=1 RUST_TEST_THREADS=1
python3 -B -m unittest -v test_remake_company_orders test_remake_ci_shards
MARCH_CORE_BACKEND=python python3 -B -m unittest -v test_remake_battle_command test_remake_tactical_ai
node tests/test_remake_company_orders.cjs
node tests/test_remake_battle_command.cjs
node tests/march_wasm_parity.cjs
cargo fmt --manifest-path crates/march-core/Cargo.toml --check
cargo test --locked --manifest-path crates/march-core/Cargo.toml
cargo clippy --locked --manifest-path crates/march-core/Cargo.toml --all-targets -- -D warnings
python3 -B game/build_march_core.py --check
