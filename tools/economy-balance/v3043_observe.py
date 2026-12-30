"""Capture the frozen V3043 matrix with complete, ordered transaction streams."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
from functools import partial
import json
from pathlib import Path
import platform
import sys
from unittest.mock import patch

from common import ROOT, TOOL_ROOT, git, sha256, to_json
from remake import command_books, logistics_strategy
from remake import transport_infrastructure as wharf
from remake.campaign import digest
import v30412_campaigns as campaigns
import v30412_replays as replays
from v3042_experiments import log, open_stream
from v231_observe import run as run_observed
from v3043_verify import sha, verify_run

PROTOCOL = TOOL_ROOT/'docs/transport-infrastructure-v3043/protocol.json'


def protocol():
    return json.loads(PROTOCOL.read_bytes())


def settings(group):
    row=protocol()['groups'][group]
    flags=replays.settings(row['base'])
    flags[wharf.FIELD]=row['facility_version']
    return flags


def identity():
    # Hash independent sides and every relevant source/config input. The tree
    # is also recorded so a later documentation-only commit is distinguishable.
    root=protocol()
    for path, expected in (root['scenario_sha256'] | root['map_and_rules_sha256']).items():
        if sha256((ROOT/path).read_bytes()) != expected:
            raise ValueError(f'Frozen input does not match: {path}')
    dirty=git('status','--porcelain','--','game','source','crates','tools/economy-balance')
    if dirty:
        raise ValueError('Identify the engine and observer in a commit before formal capture')
    head=git('rev-parse','HEAD').decode().strip()
    files=('v3043_observe.py','v30412_campaigns.py','v231_observe.py','v23_observe.py',
           'v302_audit.py','observer_v212.py','observe.py')
    return dict(head=head, source_tree=git('rev-parse','HEAD:source').decode().strip(),
                game_tree=git('rev-parse','HEAD:game').decode().strip(),
                protocol_sha256=sha256(PROTOCOL.read_bytes()),
                implementation={name:sha256((Path(__file__).parent/name).read_bytes()) for name in files},
                host=dict(os=platform.system(),arch=platform.machine(),python=sys.version.split()[0]))


def run_id(case):
    return f"{case['group']}-{case['scenario']}-{case['seed']}-{case['strategy']}"


def run_side(task):
    root, spec, source, full = task
    label=run_id(spec)
    work=root/label
    manifest=work/'identity.json'
    if manifest.is_file():
        previous=json.loads(manifest.read_bytes())
        if previous['case']!=spec or previous['source']!=source or previous['full_ledger']!=full:
            raise ValueError(f'Incompatible prior evidence: {manifest}')
        return previous
    if work.exists():
        raise ValueError(f'Unsealed capture, retain separately before retrying: {work}')
    group=spec['group']
    flags=settings(group)
    case=dict(wave='quick',scenario=spec['scenario'],seed=spec['seed'],strategy=spec['strategy'],
              months=spec['months'],variant=protocol()['groups'][group]['base'],
              source=source['head'],engine_sha=source['head'],source_diff_sha256=sha256(b''))
    opening, closing={}, {}
    flow=Counter()
    original=campaigns.RecordedCampaign.command
    original_spend=command_books.spend
    original_observer=logistics_strategy.observing
    report=campaigns.RecordedCampaign._report_ai
    emit=campaigns.RecordedCampaign._emit_event

    def event(stream, kind, row):
        flow[kind]+=1
        log(stream,kind,row)

    def command(game, action, payload, revision):
        reply=original(game,action,payload,revision)
        if action=='new':
            actual=replays.rule_snapshot(game)
            actual[wharf.FIELD]=game.state.extension.get(wharf.FIELD,0)
            expected=protocol()['natural']
            options=actual['effective_capacity_options']
            if spec['group'].startswith('C'):
                assert options==expected['concurrency_only_flags'], options
            else:
                assert options is None, options
            for field,key in [('economy_rules_version','agriculture'),('regional_market_rules_version','market'),
                              ('strategic_granary_rules_version','granary'),('weather_rules_version','weather'),
                              ('weather_forecast_version','forecast'),('transshipment_rules_version','urban_transshipment'),
                              ('transport_emergency_rules_version','emergency')]:
                assert actual[field]==expected[key], actual
            assert actual[wharf.FIELD]==flags[wharf.FIELD], actual
            opening.update(endpoint(game),active_options=actual)
        last_game[:] = [game]
        return reply

    def spend(state, city, kind):
        before = command_books.remaining(state,city.owner)
        count = original_spend(state,city,kind)
        if count:
            seq = len(state.extension['command_books']['factions'][city.owner]['orders'])
            event(books,'spend',dict(turn=state.turn,owner=city.owner,city=city.id,phase=state.phase,
                  ordinal=seq,command=kind,amount=count,before=before,
                  after=command_books.remaining(state,city.owner)))
        return count

    def battle(game,state,kind,**values):
        row=emit(game,state,kind,**values)
        if kind=='battle_result':
            event(actual,'battle_settled',dict(turn=state.turn,record=row))
        return row

    def sortie(game,state,city,action,target=None):
        result=report(game,state,city,action,target)
        if action=='attack':
            event(actual,'ai_sortie',dict(turn=state.turn,owner=city.owner,source=city.id,target=target))
        return result

    last_game=[]
    with ExitStack() as stack:
        stack.enter_context(patch.object(campaigns,'settings',lambda _:flags))
        stack.enter_context(patch.object(campaigns.RecordedCampaign,'command',command))
        if full:
            facility=open_stream(stack,work/'facility.jsonl.gz')
            actual=open_stream(stack,work/'actual.jsonl.gz')
            books=open_stream(stack,work/'books.jsonl.gz')
            stack.enter_context(patch.object(command_books,'spend',spend))
            stack.enter_context(patch.object(campaigns.RecordedCampaign,'_report_ai',sortie))
            stack.enter_context(patch.object(campaigns.RecordedCampaign,'_emit_event',battle))
            stack.enter_context(wharf.observing(lambda kind,row:event(facility,kind,row)))
            def observing(callback):
                def observe(kind,row):
                    callback(kind,row)
                    if kind in ('city_meal_settled','unit_meal_settled','relief_handoff',
                                'relief_cancelled','relief_replanned','forecast_requote'):
                        event(actual,kind,row)
                return original_observer(observe)
            stack.enter_context(patch.object(logistics_strategy,'observing',observing))
        # Reuse the existing published observation and business entry. The
        # complete city and actual consumption streams are opt-in test outputs.
        stack.enter_context(patch.object(campaigns,'run',partial(run_observed,full_ledger=full)))
        result=campaigns.run_pair_side((work,case))
        closing.update(endpoint(last_game[0]))
    folder=work/result['output']
    row=dict(id=label,case=spec,source=source,scenario_sha256=result['scenario_sha256'],
             path=str(folder.relative_to(root)),options=flags,opening=opening,closing=closing,
             events=dict(flow),full_ledger=full,completed_turns=result['result']['completed_turns'],
             outcome=result['result']['outcome'],failure=result['result']['failure'],
             terminal_checksum=result['terminal_checksum'])
    if full:
        row['sha256']={str(p.relative_to(work)):sha(p) for p in sorted(work.rglob('*')) if p.is_file()}
    to_json(manifest,row)
    print(label,row['completed_turns'],row['outcome'],flush=True)
    return row


def endpoint(game):
    state=game.to_dict()
    normalized=state['extension']
    normalized.pop(wharf.FIELD,None)
    normalized.pop(wharf.POOL,None)
    return dict(domain_sha256=digest(state),rng=state['rng'],turn=state['turn'])


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('preflight','matrix'))
    parser.add_argument('output',type=Path)
    parser.add_argument('--gate',type=Path)
    parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args()
    source=identity()
    frozen=protocol()
    cases=frozen['matrix']
    if not 1 <= args.workers <= frozen['natural']['workers_max']:
        parser.error('Worker count exceeds frozen budget')
    if args.mode=='matrix':
        gate=json.loads(args.gate.read_bytes()) if args.gate else {}
        if not all(gate.get(key)=='pass' for key in ('technical','fixed','ledger_preflight')) or \
                gate.get('source')!=source or gate.get('historical_coverage') is None:
            parser.error('Verified, matching G1/G2 results are required')
    else:
        cases=[dict(row,months=1,turns=3) for row in cases
               if row['scenario']=='208-10' and row['strategy']==211]
    plan=dict(mode=args.mode,source=source,cases=cases)
    plan_path=args.output/'plan.json'
    if plan_path.exists() and json.loads(plan_path.read_bytes())!=plan:
        raise ValueError(f'Output already contains a different plan: {plan_path}')
    to_json(plan_path,plan)
    completed=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs={pool.submit(run_side,(args.output,case,source,True)):case for case in cases}
        for job in as_completed(jobs):
            try:
                item=job.result()
                if args.mode=='matrix' and item['outcome']!='error':
                    verify_run(args.output,item)
            except Exception as error:
                for other in jobs:
                    other.cancel()
                to_json(args.output/'capture-error.json',dict(case=jobs[job],error=str(error)))
                raise
            completed.append(item)
            if item['outcome']=='error':
                for other in jobs:
                    other.cancel()
                to_json(args.output/'capture-error.json',dict(case=jobs[job],error=item['failure']))
                raise RuntimeError(f"Failed engine run {item['id']}: {item['failure']}")
    to_json(args.output/'completed.json',sorted(completed,key=lambda row:row['id']))


if __name__=='__main__':
    main()
