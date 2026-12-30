#!/bin/bash
set -euo pipefail
export PYTHONPATH=source:tests:tools/economy-balance PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
legacy=test_remake_transport_safety.RoadSafetyTests.test_archived_safe_receipt_boundaries_through_real_observer_commands
work=${1:?Provide a fresh output directory}
mkdir -p "$work"
# Keep the original oracle intact. Compare the complete set of observed
# failures with a fresh replay of the starting revision, including digests.
git archive c24a09fb1fc460cc55f4aa5d79f01931403fbb9e source | tar -x -C "$work"
ln -s "$PWD/game" "$work/game"
mkdir -p "$work/build"
ln -s "$PWD/build/march-core" "$work/build/march-core"
PYTHONPATH="$work/source:tests:tools/economy-balance" python3 -B -m unittest -v "$legacy" >"$work/control.log" 2>&1 || test $? = 1
python3 -B -m unittest -v test_remake_{reserves,supply_contracts,seasonal_pay,grain_rotation,granary_resilience,public_granary,strategic_granary,strategic_granary_v3021,grain_delivery,grain_economy,grain_flow,grain_market,grain_recovery,grain_relief,grain_security,grain_timing,industry,battle_supply,regional_market,transport_capacity,transport_emergency,transport_infrastructure,transport_safety,diplomacy,city_development} >"$work/suite.log" 2>&1 || test $? = 1
tail -4 "$work/suite.log"
python3 -B tools/grain33/check_legacy.py "$work/control.log" "$work/suite.log"
bash tools/perf31/check.sh
