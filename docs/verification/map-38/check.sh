#!/bin/bash
# Run at the repository root after render_extent.cjs --river-proof.
set -euo pipefail
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONPATH=source:game:tests
d=docs/verification/map-38
b=build/m38
shasum -a 256 -c "$d/geometry.sha256"
python3 -B "$d/survey.py"
python3 -B "$d/curves.py"
node "$d/verify.cjs"
node "$d/visibility.cjs"
python3 -B game/build_geography.py "$b" --check
python3 -B game/build_land_chart.py --check
node game/build_map_bridges.cjs --geographic --check
node game/render_regional_map.cjs --check
node game/render_seasons.cjs --check
for f in tests/test_remake_map*.cjs tests/test_remake_road_paths.cjs; do node "$f"; done
python3 -B -m unittest test_remake_web_build test_remake_map_presentation
