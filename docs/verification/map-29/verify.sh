#!/bin/sh
# Run from the repository root at the Map 2.9 revision.
set -eu
base=docs/verification/map-26
v=docs/verification/map-29
shasum -a 256 -c "$v/SHA256SUMS"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
result=$(mktemp)
bridges=$(mktemp)
trap 'rm -f "$result" "$bridges"' EXIT
for step in south positions seasons audit catalogs; do
  nice -n 15 python3 -B "$v/$step.py" > "$result"
  cmp "$v/$step.json" "$result"
done
nice -n 15 python3 -B game/build_map_relief.py --check
nice -n 15 python3 -B game/build_road_atlas.py --check > "$result"
cmp "$v/atlas.json" "$result"
nice -n 15 node "$v/lanes.cjs" > "$result"
cmp "$v/lanes.json" "$result"
nice -n 15 python3 -B game/build_atlas_water.py --check > "$result"
cmp "$v/water.json" "$result"
NODE_PATH="$PWD/tools/browser-tests/node_modules" nice -n 15 node game/build_map_bridges.cjs --output "$bridges" > "$result"
cmp game/assets/map-bridges.json "$bridges"
nice -n 15 node docs/verification/map-28/borders.cjs > "$result"
cmp "$v/border.json" "$result"
nice -n 15 node game/render_regional_map.cjs --check > "$result"
cmp "$v/repaint.json" "$result"
nice -n 15 node game/render_seasons.cjs --check > "$result"
cmp "$v/reseason.json" "$result"
for unit in map_actions map_bridges map_disasters map_grain map_military map_navigation map_people map_realms map_render_cache map_terrain map_topics road_paths loading_cover browser_scope capacity_ui preview_factions route_geometry route_controls route_options; do
  nice -n 15 node "tests/test_remake_$unit.cjs"
done
env PYTHONPATH=source:tests:game nice -n 15 python3 -B -m unittest -v test_remake_terrain_art test_remake_map_presentation test_remake_web_build.WebBuildBoundaries test_remake_http_server.HTTPBoundaryTests test_remake_route_transit test_remake_route_timing test_remake_road_disasters test_remake_road_history test_remake_road_history_sources test_remake_northern_route_pairs test_remake_southern_route_pairs test_remake_route_corridors test_remake_route_hazards test_remake_march_preview test_remake_route_render_source test_remake_road_centers test_remake_river_routes
nice -n 15 python3 -B "$v/fixtures.py" > "$result"
cmp "$base/samples.jsonl" "$result"
cp "$result" build/map26-saves/samples.jsonl
# Start a fresh local campaign server for each device, isolated from user saves.
for device in desktop touch; do
  nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
    --config "$base/local.config.mjs" --workers=1 --reporter=list --project "$device-chromium" \
    --output "build/map29-local-$device"
done
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config "$base/browser.config.mjs" --workers=1 --reporter=list --output build/map29-static
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list \
  --output build/map29-core --grep 'city road beds survive|Map 2[.]0 switches|Map 2[.]1 realm|faction resources show'
python3 -B "$v/observations.py"
