#!/bin/sh
# From the repository root, with the game test dependencies installed.
set -eu
export PYTHONPATH=source:tests:${PYTHONPATH:-} PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
target=build/kin48
mkdir -p "$target"
python3 -m unittest test_remake_family_ages test_remake_family_ai test_remake_family_changes \
  test_remake_officer_bonds test_remake_civic test_remake_households test_remake_lineage \
  test_remake_payroll_defense test_remake_civil_staff test_remake_civil_staff_campaign \
  test_remake_clerk_pool test_remake_historical_succession test_remake_succession_depositions \
  test_remake_strategy test_remake_map_military > "$target/python.txt" 2>&1
