#!/bin/sh
set -eu
export PYTHONPATH="source:tests:${PYTHONPATH:-}" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
for suite in strategy diplomacy_ui development_supply_ui order_confirm delegation_ui map_survey map_grain command_books; do
    node "tests/test_remake_$suite.cjs"
done
for file in game/app.js game/command-books.js game/domestic.js game/map-grain.js game/order-confirm.js game/strategy.js; do
    node --check "$file"
done
python3 tools/ci/run_campaign_tests.py --shard 1 --shards 6 --list-only
python3 -m unittest -v test_remake_operations test_remake_households test_remake_generated_officers \
    test_remake_delegation_replay test_remake_command_books test_remake_domestic test_remake_faction_domestic \
    test_remake_grain_security test_remake_grain_flow test_remake_industry \
    test_remake_production_trade test_remake_food test_remake_strategy test_remake_diplomacy \
    test_remake_public_granary test_remake_fiscal test_remake_strategic_ai test_remake_strategic_granary \
    test_remake_grain_economy test_remake_grain_market test_remake_grain_recovery test_remake_grain_relief \
    test_remake_grain_timing test_remake_grain_delivery
