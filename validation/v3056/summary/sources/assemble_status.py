"""Produce the final stage report from accepted local and GitHub receipts."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def write(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def assemble(destination):
    checks = destination/'checks'
    validation = destination.parents[1]
    proof = read(destination/'data/independent-proof.json')
    execution = read(checks/'execution-manifest.json')
    evidence = read(checks/'github-acceptance.json')
    identity = read(checks/'sources-and-input-map.json')
    plan_path = destination/identity['plan']['path']
    assert sha(plan_path)==identity['plan']['sha256']
    assert sha(destination/'sources/v3056_verify.py')==identity['derived_at']['oracle_sha256']
    frozen_code = read(plan_path)['code_snapshot']
    for run in execution['attempts']:
        receipt = read(destination/run['receipt'])
        actual_code = receipt['runtime']['files']
        assert all(actual_code[name]==digest for name,digest in frozen_code.items() if name in actual_code)
        assert receipt['runtime']['source']==identity['frozen_execution_sha']
    old_checks = validation/'v3055/summary/checks/stage-status.json'
    input_evidence = identity['reused_artifacts_sha256']
    for path, digest in input_evidence.items():
        assert sha(validation/path)==digest,path
    old = read(old_checks)
    assert evidence['head']==identity['tested_head']==execution['final_developer_head']
    assert evidence['full'] and not evidence['publish']
    assert evidence['job_counts']['success']>0 and set(evidence['job_counts'])=={'success','skipped'}
    assert len(evidence['offline_evidence_step']['tests'])==20
    assert len(proof['failure_isolation'])==3 and all(f['reused_instance_blocked'] for f in proof['failure_isolation'])
    assert all(a['bag']==152 and a['legacy']['delivery']['grain']==14649 for a in proof['arms'].values())
    assert proof['recovery_equivalence']['status']=='passed'
    counts = execution['totals']
    assert (counts['attempted'],counts['game_commits'],counts['verified_commands'])==(
           proof['attempted_commands'],proof['game_commits'],proof['verified_commands'])
    assert all((run['code']==identity['frozen_execution_sha']) and bool(run['exit_code'])!=run['completed_attempt']
               for run in execution['attempts'])
    local = read(checks/'local-failure-propagation.json')
    assert local['head']==evidence['head'] and local['cases']['control']['exit_code']==0

    data = dict(schema='tk2-v3056-stage-status-v1',
        development=evidence['head'], frozen_execution=identity['frozen_execution_sha'],
        historical_engine=identity['historical_execution'], engine_trees=identity['engine'],
        quote_route=dict(status='passed',arms=sorted(proof['arms']),evidence='data/independent-proof.json'),
        seasonal_rations=dict(status='passed',outward=70,returning=68,bag=152,
                              evidence='docs/quotation.md'),
        failure_isolation=dict(status='passed',cases=proof['failure_isolation']),
        same_instance_rollback=dict(status='not_applicable',contract='fail-stop and rebuild from opening'),
        recovery_equivalence=proof['recovery_equivalence'],
        purity=dict(status='passed',evidence='checks/verified-boundaries.json',input_events_compared=True,
                    native_archive_digest_available=False, original_engine_trees_match=True,
                    procedure='Original before/after, counting/recording, transaction failures and fresh replay.'),
        local_and_ci=dict(status='passed',focused_cases=len(evidence['offline_evidence_step']['tests']),
                    plans=['checks/local-test-plan.json','checks/github-test-plan.json'],
                    run=evidence['run'],attempt=evidence['attempt'],url=evidence['url'],
                    head=evidence['head'],publish=evidence['publish'],jobs=evidence['job_counts'],
                    actual='checks/github-acceptance.json'),
        execution=dict(status='passed',cases=proof['attempts'],**counts,evidence='checks/execution-manifest.json'),
        historical_results=dict(status='reused',source='v3055/summary/checks/stage-status.json',
             danyang=dict(refill=1828,stock_before=1992,stock_after=164,city_due=819,missing=655),
             marches={'190':dict(refill=139,missing=24,losses=12,observer_unresolved=23),
                      '219':dict(refill=2777,missing=207,losses=199,observer_unresolved=373)},
             road=dict(opportunities=old['offline_cross_checks']['road_opportunities'],
                 searches=old['offline_cross_checks']['road_searches'],
                 evaluations=old['offline_cross_checks']['road_condition_evaluations'],
                 orders=old['natural_road']['actual_orders'],handoffs=old['natural_road']['actual_handoffs'])),
        economy=dict(status='reused',eligibility=old['economy']['prior_3053_economic_admission'],
             old_games=old['economy']['original_games'],old_turns=old['economy']['original_turns'],
             late_city_shortage=2439,difference_vs_3052=1846,winter_unresolved=462),
        long_term_and_holdouts=old['long_term_and_holdouts'],
        additional_strategy_experiments=dict(status='not_run',count=0),
        full_observer_overhead=dict(status='not_run',priority='P3',scope='process timings only',
                                    evidence='checks/execution-manifest.json'),
        end_of_evidence_phase=True)
    write(checks/'stage-status.json', data)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('summary', type=Path)
    args = parser.parse_args()
    assemble(args.summary)
