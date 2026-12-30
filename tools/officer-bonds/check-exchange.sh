#!/bin/sh
# Run from the repository root. Keep each suite's complete log, including any failing cases.
set -eu
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source:tests:tools/economy-balance
dir=build/exchange
mkdir -p "$dir"
suite(){
    file="$dir/$1-suite.log"
    shift
    python3 -m unittest -v "$@" >"$file" 2>&1 || { tail -45 "$file"; return 1; }
    tail -4 "$file"
}
suite families test_remake_officer_bonds test_remake_households test_remake_family_changes \
    test_remake_family_ages test_remake_family_ai test_remake_ci_shards &
family=$!
suite diplomacy test_remake_diplomacy test_remake_command_books test_remake_command_books_services \
    test_remake_historical_succession test_remake_save_transfer &
diplomacy=$!
suite sorties test_remake_strategic_ai test_remake_ten_day_calendar test_remake_logistics \
    test_remake_logistics_v2 test_remake_treasures &
sorties=$!
suite equipment test_remake_equipment test_remake_equipment_campaign &
equipment=$!
status=0
for job in "$family" "$diplomacy" "$sorties" "$equipment"; do wait "$job" || status=1; done
exit "$status"
