#!/bin/sh
set -eu
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1
export CARGO_BUILD_JOBS=1 RAYON_NUM_THREADS=1 RUST_TEST_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m unittest -v \
  test_remake_battle_command test_remake_domestic test_remake_faction_domestic test_remake_treasures test_remake_treasury_campaign test_remake_city_development \
  test_remake_tactical_ai test_remake_training test_remake_battle_grid test_remake_battle_siege \
  test_remake_soldier_rules test_remake_soldier_pathfinding test_remake_tactical_campaign \
  test_remake_battle_presentation test_remake_battle_experience_v1 test_remake_battle_supply \
  test_remake_strategy test_remake_strategy_lab test_remake_ability_review \
  test_remake_battle_objectives test_remake_battle_enhanced_static test_remake_battle_deployment_reference \
  test_remake_general_tactic_gate test_remake_tactic_effects test_remake_tactic_event_snapshots \
  test_remake_chain_ai test_remake_phantom_ai test_remake_qimen_ai
for group in battle_view siege_ui battle_controls battle_fit battle_scene battle_enhancement \
    strategy treasury placement_ui library_status i18n_runtime tactic_effects_ui; do
  node "tests/test_remake_$group.cjs"
done
