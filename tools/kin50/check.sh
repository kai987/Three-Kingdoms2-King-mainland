#!/bin/sh
# From the repository root, with the game test dependencies installed.
set -eu
export PYTHONPATH=source:tests:${PYTHONPATH:-} PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
target=build/kin50
mkdir -p "$target"
python3 -m unittest test_remake_family_ages test_remake_family_ai test_remake_family_changes \
  test_remake_officer_bonds test_remake_civic test_remake_households test_remake_lineage \
  test_remake_payroll_defense test_remake_civil_staff test_remake_civil_staff_campaign \
  test_remake_clerk_pool test_remake_historical_succession test_remake_succession_depositions \
  test_remake_strategy test_remake_map_military > "$target/python.txt" 2>&1
(
  for file in tests/test_remake_*.cjs; do
    echo "RUN $file"
    node "$file" || exit 1
  done
) > "$target/javascript.txt" 2>&1
(
  python3 game/build_message_locales.py
  python3 game/build_locales.py
  for file in audit ruler_audit retainer_audit; do
    python3 "tools/scenario-history/$file.py" --check
  done
) > "$target/locales.txt" 2>&1
