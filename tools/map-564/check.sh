#!/bin/bash
set -euo pipefail
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
b=build/m564
mkdir -p "$b"
nice -n 15 python3 -m unittest test_remake_survey_march test_remake_march_preview test_remake_portrait_static \
 test_remake_view_transport test_remake_river_routes test_remake_river_network test_remake_web_build >"$b/tests.log" 2>&1
for f in portraits portrait_eras imperial_portraits survey_art mian;do
 nice -n 15 node "tests/test_remake_$f.cjs" >"$b/$f.log" 2>&1
done
nice -n 15 bash tools/map-545/check.sh >"$b/maps.log" 2>&1
nice -n 15 python3 tools/map-564/check.py >"$b/openings.tsv"
cmp "$b/openings.tsv" docs/verification/map-564/openings.tsv
bash tools/map-564/browser.sh >"$b/browser.log" 2>&1
bash tools/map-564/web.sh
