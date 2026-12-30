#!/bin/bash
# Recreate 5.11 using the recorded 5.10 survey and terrain inputs.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
base=b227925f244a71200118267233a9ed431d74d4ad
t=tools/map-511
z=build/m511
d=docs/verification/map-511
mkdir -p "$z"/{before,after} build/m510
for name in map-gis-data.js map-gis.js map-harbours.js; do
  git show "$base:game/$name" > "$z/before/$name"
done
sed "s@  game/@  $z/before/@" "$d/inputs.sha256" | shasum -a 256 -c -
shasum -a 256 -c "$d/terrain.sha256"
python3 -B "$t/banks.py"
python3 -B "$t/roads.py"
python3 -B "$t/measure.py"
python3 -B "$t/turns.py"
cmp "$z/after/map-gis-data.js" game/map-gis-data.js
node "$t/check.cjs"
python3 -B "$t/repaint.py"
node "$t/tiles.cjs"
for path in "$z/after/"*.webp; do cmp "$path" "game/assets/map-426/${path##*/}"; done
python3 -B tools/map-510/atlas.py
python3 -B tools/map-510/gallery.py
python3 -B "$t/covers.py"
cmp "$d/cover-source.csv" build/m503/public/map510/cover-source.csv
python3 -B "$t/gis.py"
shasum -a 256 -c "$d/derived.sha256"
cp "$d/"*-review.png build/m503/public/map510/
node tools/map-509/survey.cjs
bash tools/map-509/test.sh
node tests/test_remake_loading_cover.cjs
python3 -B -m unittest tests.test_remake_web_build
