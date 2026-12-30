#!/bin/sh
# Run from the project root after installing the browser-test dependencies.
set -eu
export PYTHONPATH=source:tests
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 UV_THREADPOOL_SIZE=1
python3 -B tools/map-546/audit.py
python3 -B -m unittest -v \
  test_remake_general_tactic_gate test_remake_civil_staff test_remake_civil_staff_campaign \
  test_remake_officers test_remake_politics test_remake_equipment test_remake_tactic_effects \
  test_remake_soldier_rules test_remake_battle_siege test_remake_facilities test_remake_domestic \
  test_remake_faction_domestic test_remake_diplomacy test_remake_city_development \
  test_remake_view_transport test_remake_general_tactic_campaign test_remake_facility_campaign \
  test_remake_stat_policy test_remake_original_stats
for group in i18n_runtime civil_staff diplomacy_ui facilities library_status officer_choices officer_controls \
             officer_selection equipment tactic_boundaries tactic_effects_ui; do
  echo "$group"
  node "tests/test_remake_$group.cjs"
done
node tools/map-546/browser.cjs
