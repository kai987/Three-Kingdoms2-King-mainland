#!/bin/sh
# Run at the Map 2.5 revision from the repository root.
set -eu
v=docs/verification/map-25
shasum -a 256 -c "$v/SHA256SUMS"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
if [ -n "${1:-}" ]; then
  nice -n 15 python3 -B game/build_regional_relief.py "$1" --check
fi
nice -n 15 node game/render_regional_map.cjs --check
result=$(mktemp)
trap 'rm -f "$result"' EXIT
nice -n 15 python3 -B "$v/audit.py" > "$result"
cmp "$v/audit.json" "$result"
for unit in map_actions map_bridges map_disasters map_grain map_military map_navigation map_people map_realms map_render_cache map_terrain map_topics road_paths loading_cover browser_scope; do
  nice -n 15 node "tests/test_remake_$unit.cjs"
done
env PYTHONPATH=source:tests:game nice -n 15 python3 -B -m unittest -v test_remake_terrain_art test_remake_map_presentation test_remake_web_build.WebBuildBoundaries
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list \
  --output build/map25-checks \
  --grep 'city road beds survive|pixel loading cover animates|Map 2[.]0 switches|Map 2[.]1 realm'
