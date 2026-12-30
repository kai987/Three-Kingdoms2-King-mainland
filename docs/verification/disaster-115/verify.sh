#!/bin/sh
# Run from the repository root. Rebuilds the local static site under build/web.
set -eu
v=docs/verification/disaster-115
shasum -a 256 -c "$v/SHA256SUMS"
python3 -B "$v/verify.py" | cmp "$v/summary.json" -
nice -n 15 python3 -B "$v/sample.py" | cmp "$v/turns.jsonl" -
nice -n 15 python3 -B "$v/defaults.py" | cmp "$v/defaults.txt" -
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v \
  test_remake_epidemics \
  test_remake_ci_scoped_runner.ScopedRunnerTests.test_registry_is_explicit_complete_and_unknown_modules_fail_closed \
  test_remake_ci_scope.ScopePlanTests.test_global_ui_has_all_browser_groups_without_full_rule_matrix
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v \
  test_remake_historical_disasters \
  test_remake_refugees \
  test_remake_disaster_response \
  test_remake_road_disasters.RoadDisasters.test_no_change_to_legacy_saves_or_rng \
  test_remake_locales.TraditionalLocaleTests.test_offline_rebuild_is_deterministic_without_touching_catalogs
for f in game/app.js game/events.js game/map-disasters.js game/map-people.js; do node --check "$f"; done
for f in tests/test_remake_events.cjs tests/test_remake_map_disasters.cjs tests/test_remake_map_people.cjs tests/test_remake_capacity_ui.cjs tests/test_remake_browser_scope.cjs; do nice -n 15 node "$f"; done
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list \
  --grep 'Disaster 1[.]14 and|Map 1[.]6 links|new campaigns select'
