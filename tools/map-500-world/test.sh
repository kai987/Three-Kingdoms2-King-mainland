#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export NODE_PATH="$PWD/build/m426/node_modules:$PWD/build/m325/node_modules${NODE_PATH:+:$NODE_PATH}"
if head -1 game/map-gis-data.js | grep -q 'map-506/centres.py'; then
    exec tools/map-506/test.sh
fi
cmp build/m50w/map-gis-data.js game/map-gis-data.js
for f in build/m50w/tiles/{eqc-*,world,normal,large,giant}.webp; do cmp "$f" "game/assets/map-426/${f##*/}"; done
node tools/map-426/runtime.cjs
for suite in detail navigation render_cache chronology; do
    node "tests/test_remake_map_$suite.cjs"
done
python3 -B -m unittest tests.test_remake_web_build.WebBuildBoundaries.test_gis_cache_key_tracks_world_tiles_and_forts
