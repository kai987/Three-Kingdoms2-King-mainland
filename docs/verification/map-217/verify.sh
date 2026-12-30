#!/bin/sh
# Run from the repository root in a clean checkout with the recorded toolchain.
set -eu
v=docs/verification/map-217
b=build/m217
mkdir -p "$b"
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
export RUSTUP_TOOLCHAIN=1.93.0
shasum -a 256 -c "$v/SHA256SUMS"
nice -n 14 python3 -B game/build_march_core.py --check
nice -n 14 python3 -B game/build_campaigns.py --check
nice -n 14 python3 -B game/build_geography.py "$b" --fetch --check
nice -n 14 node game/build_map_bridges.cjs --geographic --check
nice -n 14 python3 -B game/build_extent.py "$b" --fetch
nice -n 14 node tests/test_remake_map_extent.cjs > "$b/extent-report.json"
cmp "$v/extent-report.json" "$b/extent-report.json"
nice -n 14 python3 -B "$v/audit.py" "$b" > "$b/audit.json"
cmp "$v/audit.json" "$b/audit.json"
# Repainting replaces generated files. Only use this flag in a fresh worktree.
if [ "${1-}" = "--repaint" ]; then
 nice -n 14 node game/render_extent.cjs "$b"
 shasum -a 256 -c "$v/SHA256SUMS"
fi
nice -n 14 node tests/test_remake_map_geography.cjs --json > "$b/chart.json"
cmp docs/verification/map-216/chart.json "$b/chart.json"
nice -n 14 python3 -B -m unittest -v test_remake_web_build.WebBuildBoundaries test_remake_quake_losses test_remake_seismic_damage.EarthquakeDamage test_remake_route_render_source test_remake_terrain_art test_remake_route_transit test_remake_route_timing test_remake_march_save_compat test_remake_maritime test_remake_river_routes test_remake_route_corridors || exit 1
for unit in map_people map_realms map_topics map_terrain map_navigation map_render_cache map_bridges road_paths route_geometry preview_factions map_geography map_extent; do
 nice -n 14 node "tests/test_remake_$unit.cjs" >"build/m217/$unit.log" || exit 1
 echo "$unit passed"
done
browser(){
 nice -n 12 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list "$@"
}
export MAP217_STATIC=0
browser --config "$v/browser.config.mjs" --output "$b/local"
nice -n 14 python3 -B game/build_web.py
export MAP217_STATIC=1
browser --config "$v/browser.config.mjs" --output "$b/chart"
browser --config docs/verification/map-22/browser.config.mjs --output "$b/regression" \
 --grep 'map mouse/touch pan|city road beds survive|Map 2[.]1 realm|Map 2[.]4 track|wharf facilities default|Map 2[.]3 grain stocks'
