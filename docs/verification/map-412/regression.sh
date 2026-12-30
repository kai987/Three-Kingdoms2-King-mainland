#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
for t in harbours trails bridge_fit canal_art chronology road_fit road_merges road_sharing; do
    node "tests/test_remake_map_$t.cjs"
    echo "pass $t"
done
PYTHONPATH=source:game:tests python3 -B -m unittest test_remake_web_build test_remake_map_presentation test_remake_canals
