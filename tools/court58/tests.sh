#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
B=build/court58
mkdir -p "$B"
export PYTHONPATH=source:tests:${PYTHONPATH:-} PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=rust
python3 -m unittest test_remake_message_locales test_remake_dated_events test_remake_faction_counts test_remake_family_ages test_remake_scenario_economy >"$B/history.txt" 2>&1 &
history=$!
python3 -m unittest test_remake_wedding_priorities test_remake_tax_stages test_remake_tax_service test_remake_ruler_late_review test_remake_diplomacy >"$B/economy.txt" 2>&1 &
economy=$!
python3 -m unittest test_remake_family_ai test_remake_civic test_remake_households test_remake_family_changes test_remake_officer_bonds test_remake_clerk_pool >"$B/kin.txt" 2>&1 &
kin=$!
python3 -m unittest test_remake_city_expansion test_remake_historical_scenarios test_remake_node_refill_affordability test_remake_historical_campaigns test_remake_strategic_ai test_remake_history_arc >"$B/turns.txt" 2>&1 &
turns=$!
(
 for file in tests/test_remake_*.cjs;do echo "RUN $file";node "$file"||exit 1;done
) >"$B/browser-unit.txt" 2>&1 &
web=$!
for pid in "$history" "$economy" "$kin" "$turns" "$web";do wait "$pid";done
for report in history economy kin turns;do tail -4 "$B/$report.txt";done
grep -c '^RUN ' "$B/browser-unit.txt"
