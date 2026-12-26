#!/bin/bash
# Run after provisioning the physical and climate caches and the 5.61 survey viewer.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/source:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
b=build/m563
d=docs/verification/map-563
mkdir -p "$b"
run(){ nice -n 15 "$@"; }
shasum -a 256 -c "$d/inputs.sha256" >"$b/inputs.log"
run python3 tools/gis/physical.py before >"$b/before.log"
(
 source tools/map-502/env.sh
 run python3 tools/map-563/derive.py >"$b/gis.log"
 run node tools/map-563/art.cjs "$d/portraits.png" "$d/kanchi.png" >"$b/art.log"
)
run python3 game/build_history_arc.py --check
run python3 tools/map-563/openings.py >"$b/openings.tsv"
run python3 tools/map-563/page.py
run node tools/map-563/titles.cjs >"$b/titles.tsv"
for name in loading_cover events dialogue portraits survey_art; do
 run node "tests/test_remake_$name.cjs" >"$b/$name.log" 2>&1
done
bash tools/map-563/python.sh >"$b/python.log" 2>&1
run python3 -m unittest test_remake_dated_events test_remake_india >"$b/dates.log" 2>&1
run bash tools/map-545/check.sh >"$b/maps.log" 2>&1
bash tools/map-563/browser.sh >"$b/browser.log" 2>&1
bash tools/map-563/web.sh
run node tests/test_remake_map_survey.cjs >"$b/survey.log"
run python3 tools/gis/physical.py after >"$b/after.log"
if [[ -f "$d/SHA256SUMS" ]]; then
 for f in gis.log openings.tsv expected.json titles.tsv browser.log; do cmp "$b/$f" "$d/$f"; done
 shasum -a 256 -c "$d/SHA256SUMS"
fi
