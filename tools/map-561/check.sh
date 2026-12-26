#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/source:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
b=build/m561
d=docs/verification/map-561
web=build/m559/atlas/web
mkdir -p "$b"
run(){ nice -n 15 "$@"; }
shasum -a 256 -c "$d/inputs.sha256" > "$b/inputs.log"
run python3 tools/gis/physical.py before >"$b/before.log"
(
 source tools/map-502/env.sh
 run python3 tools/map-561/derive.py >"$b/derive.log"
)
cmp "$b/stations.geojson" "$d/stations.geojson"
cmp "$b/map-xiyu.js" game/map-xiyu.js
cmp "$b/xiyu.py" source/remake/xiyu.py
run python3 tools/map-561/openings.py >"$b/openings.tsv"
run python3 tools/map-561/page.py
run python3 -m unittest test_remake_xiyu test_remake_world_campaign test_remake_rim test_remake_survey_march \
 test_remake_island_weather test_remake_view_transport test_remake_road_disasters test_remake_march_preview \
 test_remake_garrison_postings test_remake_faction_counts >"$b/python.log" 2>&1
run bash tools/map-545/check.sh >"$b/maps.log" 2>&1
run python3 -I -S -B game/build_web.py --output "$web" >"$b/bundle.log" 2>&1
for file in map-{gis-data,xiyu,survey,survey-view,chronology,history,gis,realms}.js app.js court.css;do
 cmp "game/$file" "$web/$file"
done
run python3 tools/gis/physical.py after >"$b/after.log"
bash tools/map-561/browser.sh >"$b/browser.log" 2>&1
run tools/browser-tests/node_modules/.bin/playwright test --config tools/map-559/playwright.config.mjs \
 -g 'World campaign toggles districts' --workers=1 >"$b/paired.log" 2>&1
if [[ -f "$d/SHA256SUMS" ]];then
 for f in openings.tsv expected.json derive.log; do cmp "$b/$f" "$d/$f"; done
 shasum -a 256 -c "$d/SHA256SUMS"
fi
