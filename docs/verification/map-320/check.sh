#!/bin/bash
set -euo pipefail
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONPATH=source:game:tests
shasum -a 256 -c docs/verification/map-315/inputs.sha256 docs/verification/map-320/tiles.sha256
python3 -B game/build_bridge_banks.py --check
python3 -B game/build_road_field.py --check
node game/render_regional_map.cjs --check
node game/render_seasons.cjs --check
for f in tests/test_remake_map*.cjs tests/test_remake_road_paths.cjs tests/test_remake_world_chart.cjs tests/test_remake_events.cjs; do
  echo "$f"
  node "$f"
done
python3 -B -m unittest test_remake_route_transit test_remake_march_preview test_remake_road_disasters test_remake_canals test_remake_web_build test_remake_map_presentation test_remake_map_221 test_remake_world_campaign test_remake_coastal_passage
