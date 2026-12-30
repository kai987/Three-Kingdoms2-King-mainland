#!/bin/bash
set -euo pipefail
source tools/map-502/env.sh
export PYTHONPATH="$PWD/tests:$PYTHONPATH" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
b=build/m564
mkdir -p "$b" build/m555
nice -n 15 node tests/test_remake_officer_paintings.cjs >"$b/paintings.log"
nice -n 15 python3 tools/map-564/faces.py >"$b/face-status.log"
nice -n 15 python3 tools/map-555/compile.py --check >"$b/ice.log"
nice -n 15 python3 tools/map-559/coast.py >"$b/coast.log"
cmp build/m559/atlas/map-coasts.js game/map-coasts.js
for t in rings harbours pockets strokes;do
 cmp build/m559/atlas/$t.tsv docs/verification/map-559/$t.tsv
done
nice -n 15 python3 tools/map-559/measure.py >"$b/measure.log"
nice -n 15 python3 -m unittest test_remake_coastal_ice test_remake_winter_transport test_remake_winter_forecast test_remake_winter_weather >"$b/winter.log" 2>&1
nice -n 15 python3 tools/map-555/audit.py >"$b/ice-audit.log"
cmp build/m555/calendar.tsv docs/verification/map-555/calendar.tsv
# Zhouhu and three South Asian cities were introduced after 5.55.
awk -F '\t' 'BEGIN{OFS="\t"} NR>1{$3+=4}1' docs/verification/map-555/openings.tsv | cmp - build/m555/openings.tsv
