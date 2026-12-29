#!/bin/sh
# Run from the repository root, with the project's Python and JS dependencies.
set -eu
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
d=build/grain-security/tests
mkdir -p "$d"
python3 -m unittest -v test_remake_reserves test_remake_fiscal test_remake_tax_service test_remake_tax_stages test_remake_city_development test_remake_domestic test_remake_faction_domestic test_remake_industry test_remake_mining test_remake_public_granary test_remake_civil_staff test_remake_civil_staff_campaign test_remake_command_books test_remake_command_books_services test_remake_facilities test_remake_diplomacy test_remake_strategic_ai >"$d/regression.txt" 2>&1
python3 -m unittest -v test_remake_city_revenue test_remake_ten_day_calendar test_remake_strategy test_remake_food test_remake_production_trade test_remake_events test_remake_dated_events test_remake_economy_supply_events >"$d/extra.txt" 2>&1
python3 -B game/build_campaigns.py --check >"$d/catalogs.txt" 2>&1
for i in 1 2 3 4 5 6; do
  python3 tools/ci/run_campaign_tests.py --shard "$i" --shards 6 --list-only >"$d/shard-$i.txt"
done
python3 -m unittest test_remake_ci_gate test_remake_ci_scope test_remake_ci_scoped_runner test_remake_ci_shards >"$d/ci.txt" 2>&1
for f in strategy development_supply_ui order_confirm command_books preview_factions; do
  echo "$f"
  node "tests/test_remake_$f.cjs"
done >"$d/ui.txt" 2>&1
python3 -m unittest -v test_remake_grain_flow >"$d/circulation.txt" 2>&1
python3 -m unittest -v test_remake_grain_security >"$d/security.txt" 2>&1
