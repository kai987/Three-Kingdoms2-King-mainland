#!/bin/sh
# Run from the repository root after the normal native and browser test setup.
set -eu
v=docs/verification/map-214
b=build/m214
mkdir -p "$b"
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
shasum -a 256 -c "$v/SHA256SUMS"
nice -n 12 node "$v/districts.cjs" > "$b/districts.json"
cmp "$v/districts.json" "$b/districts.json"
for unit in map_realms map_people map_topics map_navigation map_render_cache map_terrain map_bridges road_paths; do
  nice -n 12 node "tests/test_remake_$unit.cjs"
done
browser(){
  nice -n 12 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list "$@"
}
export MAP214_STATIC=0
browser --config "$v/browser.config.mjs" --output "$b/local"
nice -n 12 python3 -B game/build_web.py
export MAP214_STATIC=1
browser --config "$v/browser.config.mjs" --output "$b/web"
browser --config docs/verification/map-22/browser.config.mjs --output "$b/regression" \
  --grep 'map mouse/touch pan|city road beds survive|Map 2[.]1 realm|Map 2[.]4 track'
