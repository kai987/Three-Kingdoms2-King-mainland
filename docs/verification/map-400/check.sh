#!/bin/sh
set -eu
cmp art/map-d22-unified/D2-2.png game/assets/map-d22.png
for part in navigation render_cache detail harbours extent actions topics terrain
do
 node "tests/test_remake_map_${part}.cjs"
done
PYTHONPATH=source:game:tests python3 -B -m unittest test_remake_web_build test_remake_map_presentation test_remake_canals
