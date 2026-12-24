#!/usr/bin/env bash
# From the repository root. Existing test servers are reused when present.
set -euo pipefail
source tools/map-502/env.sh
t=tools/map-514
z=build/m514
mkdir -p "$z" build/m503/public
python3 -B "$t/data.py"
python3 -B "$t/terrain.py" "$@"
node "$t/portraits.cjs"
python3 -B "$t/openings.py"
PYTHONPATH="tests:$PYTHONPATH" python3 -B -m unittest test_remake_rim test_remake_world_campaign \
    test_remake_civil_staff test_remake_civil_staff_campaign test_remake_plateau_march \
    test_remake_regional_hazards test_remake_view_transport test_remake_web_build \
    test_remake_winter_weather test_remake_civil_portrait_static
node tests/test_remake_map_realms.cjs
node tests/test_remake_map_geography.cjs
node tests/test_remake_world_chart.cjs
RIM_GIS="$z/shapes.json" node tests/test_remake_rim.cjs
python3 -B game/build_web.py --output build/m426/site
game_server=''
atlas_server=''
finish(){
  if [[ -n "$game_server" ]]; then kill "$game_server" || true; fi
  if [[ -n "$atlas_server" ]]; then kill "$atlas_server" || true; fi
}
trap finish EXIT
if ! curl -fs -o /dev/null http://127.0.0.1:8976/Three-Kingdoms2-King-mainland/; then
  TK2_STATIC_TEST_PORT=8976 node tests/browser_static_server.mjs build/m426/site >"$z/game-server.log" 2>&1 &
  game_server=$!
fi
if ! curl -fs -o /dev/null http://127.0.0.1:8977/; then
  python3 -B -m http.server 8977 --bind 127.0.0.1 --directory build/m503/public >"$z/gis-server.log" 2>&1 &
  atlas_server=$!
fi
PORT=8976 node "$t/live.cjs"
python3 -B "$t/atlas.py"
node "$t/check-ui.cjs"
