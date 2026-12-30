#!/bin/sh
# Run from the repository root at the Map 2.10 revision.
set -eu
base=docs/verification/map-26
v=docs/verification/map-210
shasum -a 256 -c "$v/SHA256SUMS"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
result=$(mktemp)
bridges=$(mktemp)
trap 'rm -f "$result" "$bridges"' EXIT
for step in south positions seasons audit; do
  nice -n 15 python3 -B "$v/$step.py" > "$result"
  cmp "$v/$step.json" "$result"
done
nice -n 15 python3 -B game/build_map_relief.py --check
nice -n 15 python3 -B game/build_road_atlas.py --check > "$result"
cmp "$v/atlas.json" "$result"
nice -n 15 node "$v/labels.cjs" > "$result"
cmp "$v/labels.json" "$result"
nice -n 15 node "$v/lanes.cjs" > "$result"
cmp "$v/lanes.json" "$result"
nice -n 15 python3 -B game/build_atlas_water.py --check > "$result"
cmp "$v/water.json" "$result"
NODE_PATH="$PWD/tools/browser-tests/node_modules" nice -n 15 node game/build_map_bridges.cjs --output "$bridges" > "$result"
cmp game/assets/map-bridges.json "$bridges"
# Ignore the destination path of this temporary file.
python3 -B - "$result" "$v/bridges.json" <<'PY'
import json,sys
a,b = [json.load(open(f)) for f in sys.argv[1:]]
a.pop('output')
b.pop('output')
assert a==b
PY
nice -n 15 node docs/verification/map-28/borders.cjs > "$result"
cmp "$v/border.json" "$result"
nice -n 15 node game/render_regional_map.cjs --check > "$result"
cmp "$v/repaint.json" "$result"
nice -n 15 node game/render_seasons.cjs --check > "$result"
cmp "$v/reseason.json" "$result"
for unit in map_actions map_bridges map_disasters map_grain map_military map_navigation map_people map_realms map_render_cache map_terrain map_topics road_paths loading_cover browser_scope capacity_ui preview_factions route_geometry route_controls route_options; do
  nice -n 15 node "tests/test_remake_$unit.cjs"
done
env PYTHONPATH=source:tests:game nice -n 15 python3 -B -m unittest -v test_remake_map_presentation test_remake_web_build.WebBuildBoundaries
nice -n 15 python3 -B "docs/verification/map-29/fixtures.py" > "$result"
cmp "$base/samples.jsonl" "$result"
mkdir -p build/map26-saves
cp "$result" build/map26-saves/samples.jsonl
# Start a fresh local campaign server for each device, isolated from user saves.
for device in desktop touch; do
  nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
    --config "$base/local.config.mjs" --workers=1 --reporter=list --project "$device-chromium" \
    --output "build/map210-local-$device"
done
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config "$base/browser.config.mjs" --workers=1 --reporter=list --output build/map210-static
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list \
  --output build/map210-core --grep 'city size labels and the report|city road beds survive|Map 2[.]0 switches|Map 2[.]1 realm|faction resources show'
python3 -B "$v/observations.py"
