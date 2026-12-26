#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
export PYTHONPATH="$PWD/source:$PWD/tests"
mkdir -p build/m557
run(){ nice -n 15 "$@"; }
run python3 tools/gis/physical.py before
(
 source tools/map-502/env.sh
 run python3 tools/map-557/verify.py
)
run python3 -m unittest test_remake_island_weather test_remake_survey_march test_remake_march_preview \
 test_remake_rim test_remake_world_climate test_remake_world_campaign test_remake_regional_hazards \
 test_remake_linked_weather test_remake_web_build
run bash tools/map-545/check.sh
for f in tests/test_remake_i18n_*.cjs; do run node "$f"; done
run python3 -I -S -B game/build_web.py --output build/m557/web
for f in map-zhouhu.js map-storms.js assets/{shipporimincho-600.woff2,notoserifjp-500.woff2,storm-bands.webp,storm-cirrus.webp}; do
 cmp "game/$f" "build/m557/web/$f"
done
run python3 tools/gis/physical.py after
bash tools/map-557/browser.sh "${1:-}"
