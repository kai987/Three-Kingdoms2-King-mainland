#!/bin/sh
# Keep all groups serial and avoid generating local assets.
set -eu
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1
export RAYON_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B -m unittest -v \
  test_remake_ability_review test_remake_battle_command test_remake_seismic_damage.FieldDamage \
  test_remake_battle_experience_v1 test_remake_general_tactic_gate test_remake_general_tactic_campaign \
  test_remake_facility_campaign.FacilityCampaignTests.test_historical_school_profile_survives_cache_save_transfer_and_same_next_rng \
  test_remake_facilities test_remake_training test_remake_domestic test_remake_city_development \
  test_remake_diplomacy.CurrentDiplomacyTests test_remake_diplomacy.ObserverDiplomacyTests \
  test_remake_politics test_remake_save_transfer test_remake_historical_governors test_remake_ci_shards
node --check game/app.js
for group in battle_command library_status officer_choices diplomacy_ui tactic_boundaries facilities save_transfer; do
    node "tests/test_remake_$group.cjs"
done
