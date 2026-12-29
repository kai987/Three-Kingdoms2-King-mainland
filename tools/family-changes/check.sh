#!/bin/sh
set -eu
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="source:tests${PYTHONPATH:+:$PYTHONPATH}"
python3 -m unittest -v test_remake_family_changes test_remake_family_ages test_remake_households \
 test_remake_family_ai test_remake_clerk_pool test_remake_diplomacy test_remake_historical_succession \
 test_remake_succession_depositions test_remake_command_books test_remake_payroll_defense test_remake_ci_shards
