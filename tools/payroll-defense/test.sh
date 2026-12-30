#!/bin/sh
# Run from the repository root with source, tests and game dependencies on PYTHONPATH.
set -eu
python3 -m unittest -v test_remake_ci_shards test_remake_civil_staff test_remake_civil_staff_campaign \
  test_remake_domestic test_remake_faction_domestic test_remake_family_ages test_remake_family_ai \
  test_remake_fiscal test_remake_generated_officers test_remake_historical_succession \
  test_remake_households test_remake_operations test_remake_session_cache test_remake_strategic_ai \
  test_remake_command_books test_remake_command_books_services test_remake_diplomacy test_remake_garrison_postings \
  test_remake_grain_flow test_remake_grain_security test_remake_grain_delivery test_remake_payroll_defense
