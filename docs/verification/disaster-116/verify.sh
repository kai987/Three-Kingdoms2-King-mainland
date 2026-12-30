#!/bin/sh
# From the root of this commit. Rebuilds build/web locally.
set -eu
v=docs/verification/disaster-116
shasum -a 256 -c "$v/SHA256SUMS"
work=$(mktemp -d)
trap 'rm -f "$work/summary.json" "$work/turns.jsonl" "$work/defaults.txt" "$work/orders.json"; rmdir "$work"' EXIT
python3 -B "$v/verify-before.py" > "$work/summary.json"
cmp "$work/summary.json" "$v/before-adjustment.json"
python3 -B "$v/verify.py" > "$work/summary.json"
cmp "$work/summary.json" "$v/summary.json"
nice -n 15 python3 -B "$v/sample.py" > "$work/turns.jsonl"
cmp "$work/turns.jsonl" "$v/turns.jsonl"
nice -n 15 python3 -B "$v/orders.py" > "$work/orders.json"
cmp "$work/orders.json" "$v/orders.json"
nice -n 15 python3 -B "$v/defaults.py" > "$work/defaults.txt"
cmp "$work/defaults.txt" "$v/defaults.txt"
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v \
  test_remake_command_books \
  test_remake_dated_events \
  test_remake_economy_v2 \
  test_remake_allied_travel.AlliedAttackTravelTests.test_ai_ally_can_reinforce_attackers_or_defenders_on_battle_days \
  test_remake_city_development.DevelopmentTests.test_income_independent_production_fields_and_difficulty \
  test_remake_road_disasters.RoadDisasters.test_no_change_to_legacy_saves_or_rng \
  test_remake_locales.TraditionalLocaleTests.test_offline_rebuild_is_deterministic_without_touching_catalogs
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v \
  test_remake_epidemics \
  test_remake_historical_disasters \
  test_remake_refugees \
  test_remake_disaster_response \
  test_remake_linked_weather \
  test_remake_ci_scoped_runner.ScopedRunnerTests.test_registry_is_explicit_complete_and_unknown_modules_fail_closed \
  test_remake_ci_scope.ScopePlanTests.test_global_ui_has_all_browser_groups_without_full_rule_matrix
for f in game/app.js game/events.js game/map-disasters.js game/map-people.js; do node --check "$f"; done
for f in tests/test_remake_events.cjs tests/test_remake_map_disasters.cjs tests/test_remake_map_people.cjs tests/test_remake_capacity_ui.cjs tests/test_remake_map_grain.cjs tests/test_remake_command_books.cjs tests/test_remake_browser_scope.cjs; do nice -n 15 node "$f"; done
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list \
  --grep 'Disaster 1[.]14 and|Map 1[.]6 links|new campaigns select'
