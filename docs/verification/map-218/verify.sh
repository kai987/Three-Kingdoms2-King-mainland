#!/bin/bash
# From the checkout root, with the Map 2.17 browser and Python environment.
set -euo pipefail
v=docs/verification/map-218
b=build/m218
mkdir -p "$b"
export PYTHONPATH=source:game:tests PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
export RUSTUP_TOOLCHAIN=1.93.0
shasum -a 256 -c "$v/SHA256SUMS"
python3 -B game/build_history.py --check > "$b/atlas.json"
cmp "$b/atlas.json" "$v/atlas.json"
python3 -B "$v/survey.py" > "$b/seats.csv"
cmp "$b/seats.csv" "$v/seats.csv"
node tests/test_remake_map_history.cjs
node tests/test_remake_map_navigation.cjs
node tests/test_remake_map_extent.cjs > "$b/map_extent.log"
cmp "$b/map_extent.log" docs/verification/map-217/extent-report.json
node tests/test_remake_events.cjs
node tests/test_remake_dialogue.cjs
python3 -B game/build_march_core.py --check
python3 -B -m unittest \
  test_remake_historical_campaigns.HistoricalCampaignTests.test_remaining_historical_chapters_emit_once_without_scripted_outcomes \
  test_remake_historical_campaigns.HistoricalCampaignTests.test_jiaozhou_chronicles_end_with_their_windows_and_preserve_strategy \
  test_remake_southern_mission test_remake_events test_remake_dated_events test_remake_message_locales \
  test_remake_web_build.EventSceneStaticBoundaries
python3 -B game/build_web.py
for mode in 0 1; do
 MAP218_STATIC="$mode" node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list \
   --config "$v/browser.config.mjs" --output "$b/chart"
done
# Opt in to the larger suite. Do not mask the five failures reproduced on 2.17.
if [ "${FULL_CHAPTERS:-0}" = 1 ]; then
 python3 -B -m unittest test_remake_historical_campaigns test_remake_southern_mission \
   test_remake_events test_remake_dated_events test_remake_message_locales test_remake_web_build.EventSceneStaticBoundaries
fi
