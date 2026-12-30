#!/bin/sh
# Run at the repository root on the recorded development revision.
set -eu
v=docs/verification/map-211-qian
b=build/qian
mkdir -p "$b"
export PYTHONPATH=source:tests:game
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
shasum -a 256 -c "$v/SHA256SUMS"
nice -n 15 python3 -B game/build_campaigns.py --check
python3 -B game/build_atlas_water.py --check
python3 -B game/build_road_atlas.py --check
nice -n 15 python3 -B "$v/audit.py" > "$b/audit.json"
nice -n 15 python3 -B "$v/legacy.py" > "$b/legacy.json"
node "$v/lanes.cjs" > "$b/lanes.json"
for name in audit legacy lanes; do cmp "$v/$name.json" "$b/$name.json"; done
for unit in maritime route_transit route_corridors route_timing river_routes march_save_compat march_preview march_supply route_hazards road_disasters logistics transport_emergency logistics_v211 logistics_v212 army_ration_budget node_refill hazard_marches route_render_source river_network road_history road_history_sources southern_route_pairs northern_route_pairs terrain_art fu_river transport_infrastructure; do
  nice -n 15 python3 -B -m unittest "test_remake_$unit"
done
for unit in map_actions map_bridges map_disasters map_grain map_military map_navigation map_people map_realms map_render_cache map_terrain map_topics road_paths loading_cover browser_scope capacity_ui preview_factions route_geometry route_controls route_options march_worker; do
  nice -n 15 node "tests/test_remake_$unit.cjs"
done
nice -n 15 node tests/march_wasm_parity.cjs
nice -n 15 python3 -B game/build_web.py
browser(){
  nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list "$@"
}
browser --config docs/verification/map-22/browser.config.mjs --project desktop-chromium --output "$b/web" \
  --grep 'city size labels and the report|city road beds survive|Map 2[.]0 switches|Map 2[.]1 realm|faction resources show|map march preview shows|march preview discloses|daily marching grain loads'
browser --config docs/verification/map-22/browser.config.mjs --output "$b/pan" --grep 'map mouse/touch pan and zoom'
browser --config "$v/browser.config.mjs" --project desktop-chromium --output "$b/chart"
