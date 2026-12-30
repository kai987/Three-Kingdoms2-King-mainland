#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
work=build/m503
out=docs/verification/map-503
mkdir -p "$work"
export PYTHONPATH="$PWD/source:$PWD/tests${PYTHONPATH:+:$PYTHONPATH}"
export MAP219_ORIGINAL="$PWD/$work/original.cjs"
git show 970064da828e7c3bc420bb75e264bea35302add3:game/map-realms.js >"$MAP219_ORIGINAL"
node tools/map-503/boundaries.cjs >"$work/all.csv"
cmp "$out/all.csv" "$work/all.csv"
for n in map_realms map_boundaries map_topics map_render_cache events world_chart; do
 node "tests/test_remake_$n.cjs"
done
python3 -B -m unittest test_remake_historical_campaigns test_remake_history_arc test_remake_historical_disasters
python3 -B tools/map-503/starts.py >"$work/starts.json"
cmp "$out/starts.json" "$work/starts.json"
python3 -B tools/map-503/catalog.py
node tools/map-503/report.cjs
if [ -n "${GAME_PORT:-}" ]; then node tools/map-503/live.cjs; fi
shasum -a 256 -c "$out/SHA256SUMS"
