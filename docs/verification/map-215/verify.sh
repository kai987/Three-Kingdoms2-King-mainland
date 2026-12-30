#!/bin/sh
# From repository root, with the Map 2.14 parent object and normal test dependencies.
set -eu
v=docs/verification/map-215
b=build/m215
mkdir -p "$b" build/m214
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
shasum -a 256 -c "$v/SHA256SUMS"
if [ ! -f "$b/coast.zip" ]; then
  curl -fLsS https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_coastline.zip -o "$b/coast.zip"
fi
nice -n 14 python3 -B "$v/coast.py"
nice -n 14 python3 -B "$v/audit.py" > "$b/audit.json"
cmp "$v/audit.json" "$b/audit.json"
for tool in build_map_relief build_atlas_water build_road_atlas build_campaigns; do
  nice -n 14 python3 -B "game/$tool.py" --check
done
nice -n 14 python3 -B game/build_regional_relief.py "$b/tiles" --fetch --check
# The passage and presentation exporters do not support --check.
# audit.py checks the actual crossing/control data against the Map 2.14 parent.
nice -n 14 node game/build_map_bridges.cjs --output "$b/bridges.json"
cmp "$b/bridges.json" game/assets/map-bridges.json
nice -n 14 node game/render_regional_map.cjs --check
nice -n 14 node game/render_seasons.cjs --check
for name in lanes areas; do
  nice -n 14 node "docs/verification/map-213/$name.cjs" > "$b/$name.json"
  cmp "$v/$name.json" "$b/$name.json"
done
nice -n 14 node "$v/registration.cjs" > "$b/registration.json"
cmp "$v/registration.json" "$b/registration.json"
nice -n 14 python3 -B -m unittest test_remake_maritime test_remake_route_corridors test_remake_route_transit test_remake_route_timing test_remake_march_save_compat test_remake_terrain_art test_remake_river_routes
for unit in map_people map_realms map_topics map_terrain map_navigation map_render_cache map_bridges road_paths route_geometry; do
  nice -n 14 node "tests/test_remake_$unit.cjs"
done
browser(){
  nice -n 14 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list "$@"
}
export MAP215_STATIC=0
browser --config "$v/browser.config.mjs" --project desktop-chromium --output "$b/local"
nice -n 14 python3 -B game/build_web.py
export MAP215_STATIC=1 MAP214_STATIC=1
browser --config "$v/browser.config.mjs" --project desktop-chromium --output "$b/chart"
browser --config docs/verification/map-214/browser.config.mjs --output "$b/districts"
browser --config docs/verification/map-22/browser.config.mjs --output "$b/regression" \
  --grep 'map mouse/touch pan|city road beds survive|Map 2[.]1 realm|Map 2[.]4 track'
