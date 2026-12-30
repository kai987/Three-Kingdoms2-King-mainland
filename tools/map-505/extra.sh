#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
for suite in preview_factions map_canal_art map_detail map_harbours; do
    node "tests/test_remake_$suite.cjs"
done
python3 -B -m unittest tests.test_remake_default_scenario tests.test_remake_web_build.EventSceneStaticBoundaries tests.test_remake_web_build.WebBuildBoundaries
