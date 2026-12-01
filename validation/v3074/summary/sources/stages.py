"""Finalize stage status from the verified evidence and completed Actions run."""
from pathlib import Path
import json

def main(root):
    def read(path):return json.loads((root/path).read_bytes())
    checks='summary/checks/'
    ci=read(checks+'ci-results.json')
    assert ci['conclusion']=='success' and ci['controlled']==dict(runner=9,entered=5,committed=4,rolled_back=1)
    assert not read(checks+'final-ci-plan.json')['publish']
    current=read(checks+'source-identity.json')
    assert current['source_equal'] and current['development']==ci['sha']
    costs=read('summary/data/transfer-comparison.json')
    assert costs['conditions'][0]['status']=='feasible' and costs['conditions'][3]['first_block']=='slots'
    sunk=read('summary/data/call-and-custody-links.json')['history_close']
    assert sunk['end_status']=='outbound' and all(n==0 for n in sunk['delivered'].values())
    data=dict(production_trees='passed',new_3074_rule=False,default_3073=False,historical_3073=True,
        four_decision_points='passed',quoted_without_domain_or_rng_changes='passed',
        controlled_shared_people_and_actual_postings='passed',both_controlled_backends='passed',
        expected_shipping_failure='passed',actual_transaction_rollback='passed',
        H68_equivalence='passed',archive_reader='passed',pre_purchase_transfer='feasible',
        first_actual_block='no_departure_slot_after_convoy',historical_transfer='not_created',
        procurement_escort_is_transfer_candidate_selected=False,competition='one_shared_departure_slot',
        opportunity_cost='located',candidate='one_conditional_reservation_for_next_study',
        historical_counterfactual='not_run',natural_observation='not_run',performance='not_run',
        full_economic_acceptance='not_evaluated',historical_outcome_if_reordered='not_evaluated',
        antecedent_experiments={'D/P':'rejected','D/B':'rejected','earlier_economic_rng_propagation':'partial'},
        technical_acceptance='passed',github_actions=ci,release=False,deploy=False)
    (root/(checks+'stage-status.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':
    main(Path(__file__).resolve().parents[2])
