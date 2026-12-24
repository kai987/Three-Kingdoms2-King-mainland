#!/bin/bash
# Run from a clean checkout with the same libvips / WebP codec versions.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
t=tools/map-513
z=build/m513
d=docs/verification/map-513
base=40f729c24047e94cdb54844189cc90ba7b4f0b85
mkdir -p "$z"/original
shasum -a 256 -c "$d/SHA256SUMS"
git archive "$base" game/assets/loading game/assets/court/red-cliffs.webp | tar -xf - -C "$z/original"
export COVER_BASE="$z/original/" VERIFY_ART=1
node "$t/survey.cjs"
node "$t/plates.cjs"
shasum -a 256 -c "$d/inputs.sha256"
node "$t/compose.cjs"
node "$t/rulers.cjs"
node "$t/bindings.cjs"
node "$t/deliver.cjs" --check
node tests/test_remake_imperial_portraits.cjs
node tests/test_remake_portraits.cjs
node tests/test_remake_loading_cover.cjs
python3 -B -m unittest discover -s tests -p test_remake_web_build.py
