#!/bin/bash
# Run from a checkout with the regular Python test dependencies and Node.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source:tests:tools/economy-balance PYTHONHASHSEED=0
out=build/frontier-seats/tests
mkdir -p "$out"
run_group() {
    local key=$1
    shift
    local modules=()
    for f in "$@"; do modules+=("test_remake_$f"); done
    if ! python3 -m unittest "${modules[@]}" >"$out/$key.log" 2>&1; then
        cat "$out/$key.log" >&2
        return 1
    fi
    echo "$key $(grep '^Ran ' "$out/$key.log")"
}
pids=()
run_group roads public_works terrain_fields survey_march road_disasters march_preview road_history road_centers frontier_seats &
pids+=("$!")
run_group world world_campaign island_weather india xiyu rim diannong world_climate &
pids+=("$!")
run_group social civic family_ai family_changes officer_bonds households family_ages &
pids+=("$!")
run_group quake historical_disasters seismic_damage seismic_recovery &
pids+=("$!")
failed=0
for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
if (( failed )); then exit 1; fi
run_group additional locales ci_shards save_transfer campaign hot_lookups
bash tools/map-545/check.sh >"$out/maps.log"
for f in tests/test_remake_{i18n_runtime,i18n_batches,strategy,road_paths}.cjs; do
    echo "$f" >>"$out/maps.log"
    node "$f" >>"$out/maps.log"
done
echo "$(grep -c '^tests/' "$out/maps.log") browser modules passed"
python3 tools/shu-roads/verify.py
python3 tools/shu-roads/observer.py
PYTHONHASHSEED=1 python3 tools/shu-roads/observer.py
