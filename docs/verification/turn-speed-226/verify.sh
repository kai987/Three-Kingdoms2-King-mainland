#!/bin/sh
# Run at the candidate root. Pass the e3e4b0fd checkout and, optionally,
# the matching prebuilt Map 2.26 checkout with identical source and game trees.
set -eu
d="$PWD/docs/verification/turn-speed-226"
out="$PWD/build/governance"
mkdir -p "$out"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 CARGO_BUILD_JOBS=1
if [ "$#" -gt 0 ]; then
    old=$(cd "$1" && pwd)
    web=$(cd "${2:-$old}" && pwd)
    git diff --exit-code e3e4b0fd "$(git -C "$web" rev-parse HEAD)" -- source game crates tools/web-runtime
    (cd "$old" && MARCH_CORE_BACKEND=python python3 -B "$d/measure.py" profile) > "$out/base.txt"
    MARCH_CORE_BACKEND=python python3 -B "$d/measure.py" profile > "$out/final.txt"
    python3 -B "$d/measure.py" run "$old"
    python3 -B game/build_web.py
    node docs/verification/map-226/web.cjs "$web"
    (cd "$old" && MARCH_CORE_BACKEND=python PYTHONPATH='' python3 -B "$d/decisions.py") > "$out/base-decisions.jsonl"
    MARCH_CORE_BACKEND=python PYTHONPATH='' python3 -B "$d/decisions.py" > "$out/new-decisions.jsonl"
    python3 -B "$d/decisions.py" "$out"
fi
node --check tests/browser_ui.spec.mjs
node tests/test_remake_browser_scope.cjs
node tests/test_remake_browser_timings.cjs
python3 -B -m unittest -v \
    test_remake_ten_day_calendar \
    test_remake_treasures \
    test_remake_battle_grid \
    test_remake_logistics \
    test_remake_maritime \
    test_remake_allied_travel \
    test_remake_supply_route_batch \
    test_remake_strategic_ai \
    test_remake_diplomacy \
    test_remake_tactical_ai \
    test_remake_chain_ai \
    test_remake_tactical_campaign \
    test_remake_economic_dependencies \
    test_remake_regional_market \
    test_remake_grain_market \
    test_remake_public_granary \
    test_remake_facilities \
    test_remake_browser_runtime \
    test_remake_session_cache \
    test_remake_view_transport
