#!/bin/sh
# Run from the repository root at the Map 2.8 revision.
set -eu
base=docs/verification/map-26
v=docs/verification/map-28
shasum -a 256 -c "$v/SHA256SUMS"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
result=$(mktemp)
bridges=$(mktemp)
trap 'rm -f "$result" "$bridges"' EXIT
for step in positions rivers colour terrain_colour seasons audit; do
  nice -n 15 python3 -B "$v/$step.py" > "$result"
  cmp "$v/$step.json" "$result"
done
nice -n 15 python3 -B game/build_atlas_water.py --check > "$result"
cmp "$v/water.json" "$result"
NODE_PATH="$PWD/tools/browser-tests/node_modules" nice -n 15 node game/build_map_bridges.cjs --output "$bridges" > "$result"
cmp game/assets/map-bridges.json "$bridges"
nice -n 15 node "$v/borders.cjs" > "$result"
cmp "$v/border.json" "$result"
nice -n 15 node game/render_regional_map.cjs --check > "$result"
cmp "$v/repaint.json" "$result"
nice -n 15 node game/render_seasons.cjs --check > "$result"
cmp "$v/reseason.json" "$result"
for unit in map_actions map_bridges map_disasters map_grain map_military map_navigation map_people map_realms map_render_cache map_terrain map_topics road_paths loading_cover browser_scope capacity_ui preview_factions route_geometry; do
  nice -n 15 node "tests/test_remake_$unit.cjs"
done
env PYTHONPATH=source:tests:game nice -n 15 python3 -B -m unittest -v test_remake_terrain_art test_remake_map_presentation test_remake_web_build.WebBuildBoundaries test_remake_http_server.HTTPBoundaryTests
nice -n 15 python3 -B "$base/fixtures.py" > "$result"
cmp "$base/samples.jsonl" "$result"
cp "$result" build/map26-saves/samples.jsonl
# Start a fresh local campaign server for each device, isolated from user saves.
for device in desktop touch; do
  nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
    --config "$base/local.config.mjs" --workers=1 --reporter=list --project "$device-chromium" \
    --output "build/map28-local-$device"
done
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config "$base/browser.config.mjs" --workers=1 --reporter=list --output build/map28-static
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list \
  --output build/map28-core --grep 'pixel loading cover animates|city road beds survive|Map 2[.]0 switches|Map 2[.]1 realm'
for source in build/map28-local-desktop build/map28-local-touch build/map28-static; do
  for saved in "$source"/*/observations.json; do
    cmp "$v/observations.json" "$saved"
  done
done
nice -n 15 python3 -B "$v/colour.py" build/map28-static/*desktop*/summer.png > "$result"
cmp "$v/colour.json" "$result"
