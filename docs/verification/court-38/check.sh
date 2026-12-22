#!/bin/sh
set -eu
export PYTHONPATH=source:tests
for part in loading_cover preview_factions map_navigation map_realms i18n_runtime; do
 node tests/test_remake_"$part".cjs
done
python3 -B -m unittest -v test_remake_web_build.EventSceneStaticBoundaries
