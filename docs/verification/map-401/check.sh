#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
node --check game/map-roadside.js
node docs/verification/map-401/shoulder.cjs
node docs/verification/map-401/terrain.cjs
node game/render_regional_map.cjs --check >/dev/null
python3 -B game/build_bridge_banks.py --check
python3 -B game/build_fort_sites.py --check
for part in navigation render_cache detail harbours extent actions topics terrain fort_sites trails bridge_fit bridges ramps chibi
do
 echo "map_$part"
 node "tests/test_remake_map_${part}.cjs"
done
PYTHONPATH=source:game:tests python3 -B -m unittest test_remake_web_build test_remake_map_presentation test_remake_canals
