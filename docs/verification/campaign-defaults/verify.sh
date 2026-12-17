#!/usr/bin/env bash
# Run from the repository root with project browser, Python and build dependencies installed.
set -euo pipefail
v=docs/verification/campaign-defaults
shasum -a 256 -c "$v/SHA256SUMS"
nice -n 15 python3 -B "$v/check.py" | cmp "$v/openings.jsonl" -
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v test_remake_ci_scoped_runner.ScopedRunnerTests.test_registry_is_explicit_complete_and_unknown_modules_fail_closed test_remake_ci_scope.ScopePlanTests.test_global_ui_has_all_browser_groups_without_full_rule_matrix && node tests/test_remake_browser_scope.cjs
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list --project desktop-chromium --grep 'new campaigns select|city intelligence shows|map mouse/touch|graded city granary|Disaster 1[.]5 reports|wharf facilities default|Disaster 1[.]14 and|Disaster 1[.]13 shows|Disaster 1[.]12 links'
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list --project touch-chromium --grep 'new campaigns select|Disaster 1[.]14 and|graded city granary|Disaster 1[.]5 reports'
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/resupply.config.mjs --workers=1 --reporter=list
TK2_V211_BROWSER=1 nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/resupply.config.mjs --workers=1 --reporter=list
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list --project desktop-chromium --grep 'a natural August drought|Map 2[.]3 grain|Map 1[.]2 combines|Disaster 1[.]1 island'
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list --grep 'a natural August drought'
env PYTHONPATH=source:tests:tools/economy-balance nice -n 15 python3 -B -m unittest -v test_remake_message_locales test_remake_save_transfer.SaveTransferTests.test_compact_header_round_trip_and_corrupt_body_are_atomic test_remake_army_ration_budget.ArmyRationBudget.test_opt_in_validation_and_old_format test_v3072_attribution.DomesticTransferEvidenceTests.test_shared_history_budget_keeps_failed_output_and_rejects_a_second_retry test_remake_epidemics
