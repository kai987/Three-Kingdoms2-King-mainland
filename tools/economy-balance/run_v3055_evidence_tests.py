"""Run the registered offline evidence tests exactly once in the required Web job."""
import sys
import unittest

from test_v3054_journeys import JourneyEvidenceTests
from test_v3055_evidence import DecisionEvidenceTests
from test_v3056_observation import ObservationEvidenceTests
from test_v3056_quotes import QuoteEvidenceTests
from test_v3071_attribution import AttributionEvidenceTests
from test_v3072_attribution import DomesticTransferEvidenceTests
from test_v3073_evidence import DomesticTransferEligibilityEvidenceTests


from test_v3074_evidence import CompetitionEvidenceTests


EXPECTED = {
    CompetitionEvidenceTests: {
        "test_enough_people","test_failed_shipping","test_transaction_pair","test_rollback_after_payment",
        "test_mapping_is_narrow","test_selection_cannot_stand_for_formal_loading","test_missing_or_unsealed_history_rejected",
    },
    DomesticTransferEligibilityEvidenceTests: {
        'test_off_legacy_binding_is_fixed_and_sha_mismatch_rejected',
        'test_transparent_actual_paid_turn_and_rejected_turn',
        'test_ordered_actual_and_missing_global_coverage_fail_closed',
        'test_queue_snapshot_preserves_actual_mutable_inputs',
    },
    DomesticTransferEvidenceTests: {
        'test_live_commands_preserve_world_save_rng_order_and_call_counts_after_rollback',
        'test_real_services_scope_parent_short_circuit_and_exception',
        'test_replayed_mirror_must_exist_and_match_arm_command_order_state_and_rng',
        'test_shared_history_budget_keeps_failed_output_and_rejects_a_second_retry',
    },
    AttributionEvidenceTests: {
        'test_completion_and_same_case_effect_gate',
        'test_controlled_wait_paid_meal_exact_custody_and_motion',
        'test_fractional_credit_and_inherited_rights',
        'test_historical_wait_requires_scope_selected_journey_and_unique_ordered_debit',
        'test_live_trace_transparency_and_transaction_failure',
        'test_n2_frozen_rollup_and_ambiguous_identity',
        'test_weather_is_a_component_of_the_actual_posting',
    },
    JourneyEvidenceTests: {
        'test_actual_multi_withdrawals_and_city_defender_with_no_own_entrance',
        'test_cycle_is_detected_and_signature_ambiguity_has_no_fallback',
        'test_duplicates_and_invalid_explicit_reference_fail',
        'test_genuine_inheritance_chain_policy_preserves_explicit_journey_order',
        'test_missing_real_predecessor_and_missing_settlement_have_distinct_reasons',
        'test_real_delayed_battle_settlement_and_no_field_shortage',
        'test_wrong_scope_commit_tick_and_conflicting_actor_fail',
    },
    DecisionEvidenceTests: {
        'test_actual_refill_with_protection_off_and_later_nonzero_city_meal',
        'test_capture_snapshot_survives_same_command_resource_changes',
        'test_observer_request_is_not_an_ai_plan_or_road_offer',
        'test_original_record_receipts_detect_serialization_or_order_mismatch',
        'test_real_failed_transaction_rolls_back_buffer_and_call_counts',
        'test_road_target_can_hit_same_condition_twice',
    },
    ObservationEvidenceTests: {
        'test_existing_episode_mutation_can_only_recover_from_clean_prefix',
        'test_new_request_rejection_invalidates_complete_composition',
        'test_partial_legacy_and_diagnostic_writes_fail_stop_after_game_commit',
        'test_real_hook_lifetime_on_success_and_failure',
    },
    QuoteEvidenceTests: {
        'test_both_observed_arms_reconcile_route_and_food',
        'test_incomplete_attempt_cannot_be_used_as_success',
        'test_missing_core_inputs_and_wrong_parent_direction_offset_fee_fail',
    },
}


def main():
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for case, expected in EXPECTED.items():
        methods = loader.getTestCaseNames(case)
        if set(methods)!=expected or len(methods)!=len(expected):
            raise SystemExit(f'{case.__name__}: expected {sorted(expected)}, discovered {methods}')
        suite.addTests(loader.loadTestsFromTestCase(case))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return int(not result.wasSuccessful() or bool(result.skipped) or
               result.testsRun!=sum(map(len,EXPECTED.values())))


if __name__=='__main__':
    sys.exit(main())
