#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/source:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
b=build/m562
d=docs/verification/map-562
web=build/m559/atlas/web
mkdir -p "$b" build/m561
run(){ nice -n 15 "$@"; }
shasum -a 256 -c "$d/inputs.sha256" > "$b/inputs.log"
run python3 tools/gis/physical.py before >"$b/before.log"
(
 source tools/map-502/env.sh
 run node tools/map-562/art.cjs --check >"$b/encode.log"
)
run python3 game/build_history_arc.py --check
for name in loading_cover events dialogue survey_art;do
 run node tests/test_remake_"$name".cjs >"$b/$name.log" 2>&1
done
run python3 -m unittest test_remake_history_arc test_remake_web_build.EventSceneStaticBoundaries \
 test_remake_xiyu test_remake_world_campaign test_remake_view_transport >"$b/python.log" 2>&1
run bash tools/map-545/check.sh >"$b/maps.log" 2>&1
run python3 -I -S -B game/build_web.py --output "$web" >"$b/bundle.log" 2>&1
for file in map-{survey-view,realms}.js app.js court.css events.js events.css dialogue.js loading-cover.js \
 assets/loading/history/{,4k/}record-201.webp assets/event-scenes/historical-arc-xiyu.webp;do
 cmp "game/$file" "$web/$file"
done
run python3 tools/gis/physical.py after >"$b/after.log"
run python3 tools/map-562/replay.py >"$b/replay.log"
bash tools/map-562/browser.sh >"$b/browser.log" 2>&1
cp docs/verification/map-561/expected.json build/m561/
run python3 tools/map-561/page.py
bash tools/map-561/browser.sh >"$b/positions.log" 2>&1
run tools/browser-tests/node_modules/.bin/playwright test --config tools/map-559/playwright.config.mjs \
 -g 'World campaign toggles districts|Map 2.1 realm boundaries' --workers=1 >"$b/paired.log" 2>&1
if [[ -f "$d/SHA256SUMS" ]];then
 for f in encode.log replay.log browser.log positions.log;do cmp "$b/$f" "$d/$f";done
 shasum -a 256 -c "$d/SHA256SUMS"
fi
