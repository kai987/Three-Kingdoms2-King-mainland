#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/source:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
b=build/m559/atlas
mkdir -p "$b" build/m555
run(){ nice -n 15 "$@"; }
run shasum -a 256 -c docs/verification/map-559/inputs.sha256
run python3 tools/gis/physical.py before >"$b/physical-before.log"
(
 source tools/map-502/env.sh
 run python3 tools/map-559/coast.py >"$b/derive.log"
 cmp "$b/map-coasts.js" game/map-coasts.js
 run python3 tools/map-559/gap.py >"$b/gap.log"
 run python3 tools/map-559/measure.py >"$b/measure.log"
 run python3 tools/map-554/verify.py --installed >"$b/water.log"
 run python3 tools/map-555/compile.py --check >"$b/ice.log"
 run python3 tools/map-555/audit.py >"$b/ice-audit.log"
 cmp build/m555/calendar.tsv docs/verification/map-555/calendar.tsv
 # 5.57 adds exactly one island city to each 5.55 roster.
 awk -F '\t' 'BEGIN{OFS="\t"} NR>1{$3+=1}1' docs/verification/map-555/openings.tsv | cmp - build/m555/openings.tsv
)
run bash tools/map-545/check.sh >"$b/maps.log" 2>&1
run python3 -I -S -B game/build_web.py --output "$b/web" >"$b/bundle.log"
for f in map-{survey,coasts,zhouhu,gis-data,border-curves,survey-view,realms,gis,people}.js app.js;do cmp "game/$f" "$b/web/$f";done
run python3 tools/gis/physical.py after >"$b/physical-after.log"
run tools/browser-tests/node_modules/.bin/playwright test --config tools/map-559/playwright.config.mjs -g 'World campaign toggles districts' --workers=1 > "$b/paired.log" 2>&1
run python3 tools/map-559/page.py
run node tools/map-559/titles.cjs > "$b/titles.tsv"
bash tools/map-559/browser.sh > "$b/browser.log" 2>&1
