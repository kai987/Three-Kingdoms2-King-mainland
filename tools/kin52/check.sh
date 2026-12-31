#!/bin/sh
set -eu
export PYTHONPATH=source:tests:${PYTHONPATH:-} PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
B=build/kin52
mkdir -p "$B"
python3 -m unittest test_remake_dated_events test_remake_historical_campaigns test_remake_strategic_ai >"$B/dated.txt" 2>&1 &
first=$!
python3 -m unittest test_remake_historical_scenarios test_remake_city_expansion test_remake_faction_counts >"$B/opening.txt" 2>&1 &
second=$!
(
  for file in tests/test_remake_*.cjs; do
    echo "RUN $file"
    node "$file" || exit 1
  done
) >"$B/javascript.txt" 2>&1 &
third=$!
python3 game/build_message_locales.py
python3 game/build_locales.py
wait "$first"
wait "$second"
wait "$third"
