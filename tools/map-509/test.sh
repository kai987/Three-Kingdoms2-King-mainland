#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
for suite in tests/test_remake_map_*.cjs tests/test_remake_world_chart.cjs; do
    echo "${suite}"
    node "$suite"
done
node tools/map-426/runtime.cjs
node tools/map-509/survey.cjs
python3 -B -m unittest tests.test_remake_web_build.WebBuildBoundaries.test_gis_cache_key_tracks_world_tiles_and_forts
python3 -B tools/map-509/shore.py
python3 -B tools/map-509/pair.py
