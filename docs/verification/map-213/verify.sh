#!/bin/sh
# Single-worker, repository root, with the baseline objects in the local Git history.
set -eu
v=docs/verification/map-213
b=build/m213
mkdir -p "$b"
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
shasum -a 256 -c "$v/SHA256SUMS"
python3 -B "$v/delta.py" > "$b/map_212_legacy.py"
cmp "$b/map_212_legacy.py" source/remake/map_212_legacy.py
for tool in build_campaigns build_atlas_water build_road_atlas; do
  nice -n 15 python3 -B game/"$tool".py --check
done
for name in audit basins legacy directions; do
  nice -n 15 python3 -B "$v/$name.py" > "$b/$name.json"
  cmp "$v/$name.json" "$b/$name.json"
done
for name in lanes areas; do
  nice -n 15 node "$v/$name.cjs" > "$b/$name.json"
  cmp "$v/$name.json" "$b/$name.json"
done
nice -n 15 python3 -B -m unittest test_remake_maritime test_remake_river_routes test_remake_route_corridors test_remake_route_transit test_remake_route_timing test_remake_march_preview test_remake_march_save_compat test_remake_transport_infrastructure test_remake_route_render_source test_remake_route_hazards test_remake_road_disasters test_remake_river_network test_remake_terrain_art test_remake_fu_river test_remake_yangtze_headwaters test_remake_northern_route_pairs test_remake_southern_route_pairs
for unit in map_people map_realms map_topics map_terrain map_navigation map_render_cache map_bridges road_paths route_geometry route_options march_worker; do
  nice -n 15 node tests/test_remake_"$unit".cjs
done
nice -n 15 node --v8-pool-size=1 tests/march_wasm_parity.cjs
nice -n 15 python3 -B game/build_web.py
browser(){
  nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list --project desktop-chromium "$@"
}
browser --config "$v/browser.config.mjs" --output "$b/chart"
browser --config docs/verification/map-22/browser.config.mjs --output "$b/static" \
  --grep 'map mouse/touch pan|city road beds survive|Map 2[.]1 realm|Map 2[.]4 track|map march preview shows|march preview discloses'
