#!/bin/bash
# Compare against 5.11 without replacing the installed game.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
base=aabcb369ec4a90adf70a02ae41bb3ea7b9ff7f9e
t=tools/map-512
z=build/m512
d=docs/verification/map-512
mkdir -p "$z"/{before,after,baseline,raw,tiles} build/m511/before
git archive "$base" game/assets/map-426 game/map-landscape.js game/map-gis.js | tar -xf - -C "$z/baseline"
export MAP511_TILES="$z/baseline/game/assets/map-426/"
git show b227925f244a71200118267233a9ed431d74d4ad:game/map-gis-data.js > build/m511/before/map-gis-data.js
sed -e "s@  game/map-gis.js@  $z/baseline/game/map-gis.js@" -e "s@  game/map-landscape.js@  $z/baseline/game/map-landscape.js@" "$d/inputs.sha256" | shasum -a 256 -c -
shasum -a 256 -c docs/verification/map-511/terrain.sha256
shasum -a 256 -c "$d/terrain.sha256"
python3 -B "$t/reserve.py"
bash "$t/render.sh"
node "$t/encode.cjs"
node "$t/verify.cjs"
for name in selection seams panels; do cmp "$d/$name.tsv" "$z/$name.tsv"; done
for panel in "$z/tiles/"*.webp; do cmp "$panel" "game/assets/map-426/${panel##*/}"; done
node "$t/covers.cjs"
cmp "$d/art.tsv" "$z/art.tsv"
python3 -B "$t/sync.py"
shasum -a 256 -c "$d/derived.sha256"
node tools/map-511/check.cjs
bash tools/map-509/test.sh
node tests/test_remake_loading_cover.cjs
python3 -B -m unittest tests.test_remake_web_build
