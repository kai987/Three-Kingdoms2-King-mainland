#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
tools/map-500-world/test.sh
python3 -B tools/map-504/check.py
for suite in map_harbours map_render_cache map_military map_trails map_realms map_boundaries world_chart loading_cover; do
    node "tests/test_remake_$suite.cjs"
done
python3 -B -m unittest tests.test_remake_web_build.EventSceneStaticBoundaries.test_historical_covers_have_distinct_previews_and_4k_art_at_both_entry_points
