#!/bin/sh
# Run from the repository root at the Map 2.6 revision.
set -eu
v=docs/verification/map-26
shasum -a 256 -c "$v/SHA256SUMS"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
result=$(mktemp)
trap 'rm -f "$result"' EXIT
nice -n 15 node "$v/borders.cjs" > "$result"
cmp "$v/border.json" "$result"
nice -n 15 node game/render_seasons.cjs --check > "$result"
cmp "$v/repaint.json" "$result"
nice -n 15 python3 -B "$v/audit.py" > "$result"
cmp "$v/audit.json" "$result"
nice -n 15 python3 -B docs/verification/map-25/audit.py > "$result"
cmp docs/verification/map-25/audit.json "$result"
for unit in map_actions map_bridges map_disasters map_grain map_military map_navigation map_people map_realms map_render_cache map_terrain map_topics road_paths loading_cover browser_scope capacity_ui preview_factions route_geometry; do
  nice -n 15 node "tests/test_remake_$unit.cjs"
done
env PYTHONPATH=source:tests:game nice -n 15 python3 -B -m unittest -v test_remake_terrain_art test_remake_map_presentation test_remake_web_build.WebBuildBoundaries test_remake_http_server.HTTPBoundaryTests
nice -n 15 python3 -B "$v/fixtures.py" > "$result"
cmp "$v/samples.jsonl" "$result"
cp "$result" build/map26-saves/samples.jsonl
# Start a fresh local campaign server for each device, isolated from user saves.
for device in desktop-chromium touch-chromium; do
  nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
    --config "$v/local.config.mjs" --workers=1 --reporter=list --project "$device" \
    --output "build/map26-local-$device"
done
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config "$v/browser.config.mjs" --workers=1 --reporter=list --output build/map26-seasons-check
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list \
  --output build/map26-campaign-check --grep 'pixel loading cover animates|city road beds survive|Map 2[.]0 switches|Map 2[.]1 realm|Map 1[.]3 distinguishes|Disaster 1[.]12 links|Map 2[.]3 grain|Han Sui and the December|faction resources show|map mouse/touch pan|observer speed changes'
