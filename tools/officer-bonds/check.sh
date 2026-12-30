#!/bin/sh
set -eu
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="source:tests${PYTHONPATH:+:$PYTHONPATH}"
mkdir -p build/s30
suite() {
    log="build/s30/$1.txt"
    shift
    python3 -m unittest -v "$@" >"$log" 2>&1 || { tail -30 "$log"; return 1; }
    tail -4 "$log"
}
suite family test_remake_officer_bonds test_remake_family_changes test_remake_family_ages \
 test_remake_households test_remake_family_ai test_remake_ci_shards &
family=$!
suite strategy test_remake_domestic test_remake_treasures test_remake_facilities \
 test_remake_strategic_ai test_remake_ten_day_calendar &
strategy=$!
suite battle test_remake_battle_command test_remake_battle_grid test_remake_battle_siege \
 test_remake_tactical_ai test_remake_tactic_effects test_remake_diplomacy test_remake_command_books &
battle=$!
rc=0
for job in "$family" "$strategy" "$battle"; do
    wait "$job" || rc=1
done
exit "$rc"
