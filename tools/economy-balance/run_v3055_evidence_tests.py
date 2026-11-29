"""Run the registered offline evidence tests exactly once in the required Web job."""
import sys
import unittest

from test_v3054_journeys import JourneyEvidenceTests
from test_v3055_evidence import DecisionEvidenceTests


EXPECTED = {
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
