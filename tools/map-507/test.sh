#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
for test in loading_cover preview_factions map_render_cache map_navigation map_chronology world_chart; do
 node "tests/test_remake_$test.cjs"
done
python3 -B -m unittest tests.test_remake_web_build.EventSceneStaticBoundaries.test_historical_covers_have_distinct_previews_and_4k_art_at_both_entry_points
