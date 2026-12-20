#!/bin/sh
# From the candidate root, with project dependencies installed. Baseline is $1.
set -eu
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
out=build/governance
mkdir -p "$out"
dir=docs/verification/map-226
python3 -B game/build_land_chart.py --check
node game/build_map_bridges.cjs --geographic --check
python3 -B -m unittest test_remake_battle_grid test_remake_maritime test_remake_allied_travel test_remake_supply_route_batch test_remake_tactical_ai test_remake_world_campaign test_remake_hot_lookups test_remake_troop_types test_remake_tactical_campaign test_remake_strategic_ai
python3 -B -m unittest test_remake_browser_runtime test_remake_session_cache test_remake_view_transport
python3 -B game/build_web.py
node "$dir/names.cjs" >"$out/names.jsonl"
cmp "$out/names.jsonl" "$dir/names.jsonl"
for f in tests/test_remake_*.cjs; do node "$f"; done
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
    --config tools/browser-tests/playwright.config.mjs --workers=1 \
    --project=desktop-chromium --project=touch-chromium \
    --grep 'dated Xiaopei|World campaign|city road beds'
if [ "$#" -gt 0 ]; then
    old=$(cd "$1" && pwd)
    here="$PWD"
    (cd "$old" && MARCH_CORE_BACKEND=python python3 -B "$here/$dir/profile_turns.py")
    MARCH_CORE_BACKEND=python python3 -B "$dir/profile_turns.py"
    python3 -B "$dir/turns.py" "$old"
    node "$dir/web.cjs" "$old"
fi
