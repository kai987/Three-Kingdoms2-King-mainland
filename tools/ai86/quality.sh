#!/usr/bin/env bash
set -eu
python3 -B -c "from tools.ci.run_campaign_tests import load_registry; print(load_registry()[1])"
python3 game/build_march_core.py --check
python3 -B -m unittest -v \
  test_remake_transport_coordination.CoordinationTests.test_fresh_single_source_reuses_only_verified_physics \
  test_remake_transport_coordination.CoordinationTests.test_only_the_final_read_without_an_attempt_can_feed_the_next_decision \
  test_remake_transport_coordination.CoordinationTests.test_empty_rescue_pass_and_repeated_unshipped_requirements \
  test_remake_grain_delivery.Delivery.test_diplomatic_order_is_one_physical_delivery \
  test_remake_equipment.EquipmentTests.test_cached_equipment_stats_have_private_items_and_track_health \
  test_remake_tax_stages.TaxStages.test_real_damage_triggers_only_when_enabled_no_double_reduction
python3 -B -m unittest test_remake_{engine_batches,supply_route_batch,transport_coordination,strategic_ai,ai_decisions,economic_dependencies,faction_domestic,winter_supply,grain_delivery,public_granary,strategic_granary,strategic_granary_v3021}
python3 -B -m unittest test_remake_{domestic,tax_service,tax_stages,equipment,equipment_campaign,session_cache,view_transport,preview_transport}
MARCH_CORE_BACKEND=python python3 -B -m unittest test_remake_{strategic_ai,supply_route_batch,economic_dependencies,transport_coordination}
python3 -B -m unittest test_remake_{convoy_rescue,seasonal_pay,facilities,grain_relief}
node tests/march_wasm_parity.cjs
