#!/bin/bash
# Run from the project root after preparing the 5.57 GIS viewer and dependencies.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
export PYTHONPATH="$PWD/source:$PWD/tests"
out=build/m558
mkdir -p "$out"
run(){ nice -n 15 "$@"; }
shasum -c docs/verification/map-558/inputs.sha256
run python3 tools/gis/physical.py before >"$out/physical-before.log"
(
 source tools/map-502/env.sh
 run python3 tools/map-558/locate.py >"$out/locate.log"
 run python3 tools/map-558/curves.py >"$out/verify.log"
 run python3 tools/map-558/verify.py >>"$out/verify.log"
)
run python3 tools/map-558/page.py
run bash tools/map-545/check.sh >"$out/maps.log" 2>&1
run python3 -I -S -B game/build_web.py --output "$out/web" >"$out/bundle.log" 2>&1
for f in map-{survey,zhouhu,gis-data,border-curves,survey-view,realms,navigation,gis}.js app.js; do
 cmp game/"$f" "$out/web/$f"
done
sed "s|url('/assets/|url('assets/|g" game/style.css | cmp - "$out/web/style.css"
run tools/browser-tests/node_modules/.bin/playwright test --config tools/map-558/playwright.config.mjs \
 -g 'World campaign toggles districts' --workers=1 >"$out/paired.log" 2>&1
bash tools/map-558/browser.sh "${1:-}" >"$out/browser.log" 2>&1
run python3 tools/map-558/page.py
run python3 tools/gis/physical.py after >"$out/physical-after.log"
shasum -c docs/verification/map-558/inputs.sha256
