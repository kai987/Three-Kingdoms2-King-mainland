#!/bin/sh
# Run at repository root with the 2.15 commit available, project dependencies
# and Chromium installed. Only the offline compiler fetches pinned public data.
set -eu
v=docs/verification/map-216
b=build/m216
mkdir -p "$b"
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
shasum -a 256 -c "$v/SHA256SUMS"
nice -n 14 python3 -B game/build_geography.py "$b" --fetch --check
nice -n 14 node game/build_map_bridges.cjs --geographic --check
nice -n 14 python3 -B game/build_campaigns.py --check
nice -n 14 node game/render_regional_map.cjs --check
nice -n 14 node game/render_seasons.cjs --check
nice -n 14 node tests/test_remake_map_geography.cjs --json > "$b/chart.json"
cmp "$v/chart.json" "$b/chart.json"
nice -n 14 python3 -B "$v/audit.py" > "$b/audit.json"
cmp "$v/audit.json" "$b/audit.json"
nice -n 14 python3 -B -m unittest test_remake_maritime test_remake_route_corridors test_remake_route_transit test_remake_route_timing test_remake_march_save_compat test_remake_terrain_art test_remake_river_routes test_remake_route_render_source test_remake_aftershocks test_remake_road_disasters test_remake_transport_infrastructure
nice -n 14 python3 -B -m unittest test_remake_web_build.WebBuildBoundaries test_remake_quake_losses test_remake_seismic_damage.EarthquakeDamage test_remake_route_render_source test_remake_terrain_art
for unit in map_people map_realms map_topics map_terrain map_navigation map_render_cache map_bridges road_paths route_geometry preview_factions map_geography; do
  nice -n 14 node "tests/test_remake_$unit.cjs"
done
browser(){
  nice -n 12 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list "$@"
}
export MAP216_STATIC=0
browser --config "$v/browser.config.mjs" --output "$b/local"
nice -n 14 python3 -B game/build_web.py
export MAP216_STATIC=1
browser --config "$v/browser.config.mjs" --output "$b/chart"
browser --config docs/verification/map-22/browser.config.mjs --output "$b/regression" \
  --grep 'map mouse/touch pan|city road beds survive|Map 2[.]1 realm|Map 2[.]4 track|wharf facilities default|Map 2[.]3 grain stocks'
# Optional paired diagnostic. Returns the normal test runner exit status.
if [ "${1-}" = "--extended" ]; then
  nice -n 14 python3 -B -m unittest test_remake_web_build.WebBuildBoundaries test_remake_quake_losses test_remake_seismic_damage test_remake_map_military
fi
