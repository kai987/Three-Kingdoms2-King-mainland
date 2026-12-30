#!/bin/bash
set -euo pipefail
source tools/map-502/env.sh
d=docs/verification/map-515
for suite in portraits civil_portraits imperial_portraits officer_paintings battle_scene map_harbours map_realms world_chart;do
  node "tests/test_remake_$suite.cjs"
done >"$d/node-tests.log" 2>&1
PYTHONPATH="tests:$PYTHONPATH" python3 -B -m unittest test_remake_web_build test_remake_world_campaign test_remake_portrait_static test_remake_portraits test_remake_civil_portrait_static test_remake_retainer_portraits >"$d/python-tests.log" 2>&1
