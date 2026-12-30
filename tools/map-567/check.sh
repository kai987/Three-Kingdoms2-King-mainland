#!/bin/bash
# Run from the root. The replay creates only temporary working files.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="source:tests" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
dir=docs/verification/map-567
mkdir -p build/m567
scratch=$(mktemp -d build/m567/recheck.XXXXXX)
trap 'rm -rf "$scratch"' EXIT
nice -n 17 shasum -a 256 -c "$dir/inputs.sha256"
nice -n 17 node tools/map-567/rules.cjs > "$scratch/rules.json"
cmp "$dir/rules.json" "$scratch/rules.json"
nice -n 17 python3 tools/map-567/compare.py "$scratch"
for name in openings factions; do cmp "$dir/$name.tsv" "$scratch/$name.tsv"; done
nice -n 17 python3 tools/map-567/observations.py
nice -n 17 python3 tools/map-567/cattle.py
for test in facilities development_supply_ui map_grain view_cache events order_confirm; do
 nice -n 17 node "tests/test_remake_$test.cjs"
done
nice -n 17 python3 -m unittest test_remake_city_development.AgriculturalRegionTests test_remake_node_refill_affordability \
 test_remake_ability_review.HistoricalLearningTests test_remake_facilities.FacilityTests \
 test_remake_march_save_compat.MarchReferenceBaselineTests test_remake_march_save_compat.HistoricalOpeningInputTests
for stage in "$@"; do
 case "$stage" in
  terrain)
   nice -n 17 shasum -a 256 -c "$dir/terrain.sha256"
   (source tools/map-502/env.sh; nice -n 17 python3 tools/map-567/terrain.py "$scratch")
   cmp "$dir/districts.tsv" "$scratch/districts.tsv"
   cmp source/remake/agro_data.py "$scratch/agro_data.py";;
  openings)
   mode=0
   for name in control natural fields policies; do
    nice -n 17 python3 tools/map-567/openings.py "$mode" > "$scratch/$name.tsv"
    cmp "$dir/$name.tsv" "$scratch/$name.tsv"
    mode=$((mode+1))
   done
   nice -n 17 python3 tools/map-567/openings.py 2 civil_private > "$scratch/private.tsv"
   cmp "$dir/private.tsv" "$scratch/private.tsv"
   nice -n 17 python3 tools/map-567/openings.py 5 > "$scratch/limited.tsv"
   cmp "$dir/limited.tsv" "$scratch/limited.tsv";;
  observe)
   nice -n 17 python3 tools/map-567/observe.py > "$scratch/observations.tsv"
   nice -n 17 python3 tools/map-567/observations.py "$scratch/observations.tsv"
   nice -n 17 python3 tools/map-567/replay_teams.py
   nice -n 17 python3 tools/map-567/observe.py --oxen > "$scratch/oxen.tsv"
   nice -n 17 python3 tools/map-567/cattle.py "$scratch/oxen.tsv";;
  *) echo "unknown stage: $stage" >&2; exit 2;;
 esac
done
