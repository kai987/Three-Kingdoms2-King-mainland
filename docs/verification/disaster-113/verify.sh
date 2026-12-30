#!/bin/sh
# From the repository root on a clean checkout. The browser run rebuilds build/web.
set -eu
v=docs/verification/disaster-113
shasum -a 256 -c "$v/SHA256SUMS"
out=$(mktemp)
trap 'rm -f "$out"' EXIT
nice -n 15 python3 -B "$v/sample.py" > "$out"
cmp "$v/sample.jsonl" "$out"
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v \
  test_remake_refugees test_remake_linked_weather test_remake_seismic_recovery \
  test_remake_seismic_damage.EarthquakeDamage.test_fire_and_disease_are_conditional_and_not_two_debits \
  test_remake_historical_disasters.HistoricalDisasters.test_chibi_garrisons_and_jianan_civilians \
  test_remake_historical_disasters.HistoricalDisasters.test_calendar_once_player_and_observer \
  test_remake_disaster_response
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v \
  test_remake_ci_scoped_runner.ScopedRunnerTests.test_registry_is_explicit_complete_and_unknown_modules_fail_closed \
  test_remake_ci_scope.ScopePlanTests.test_global_ui_has_all_browser_groups_without_full_rule_matrix
for f in tests/test_remake_map_*.cjs tests/test_remake_browser_scope.cjs
do
    nice -n 15 node "$f"
done
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list \
  --grep 'Disaster 1[.]1[23] |Map 2[.][03] |manual treasure transport'
