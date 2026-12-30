#!/bin/sh
set -eu
prior=${1:-../map-223}
v=docs/verification/map-224
mkdir -p build/m224
export NODE_PATH="$PWD/tools/browser-tests/node_modules" PYTHONPATH=source:game:tests PYTHONDONTWRITEBYTECODE=1 RUSTUP_TOOLCHAIN=1.93.0 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
nice -n 14 python3 -B "$v/measure.py" "$prior"
nice -n 14 python3 -B -m unittest -v test_remake_faction_palette test_remake_map_presentation
for t in map_extent map_history map_terrain map_realms map_render_cache preview_factions road_paths capacity_ui events; do
  nice -n 14 node "tests/test_remake_$t.cjs"
done
nice -n 14 python3 -B game/build_web.py
for static in 0 1; do
  MAP224_STATIC=$static nice -n 12 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list --config "$v/browser.config.mjs" --output build/m224/chart
done
