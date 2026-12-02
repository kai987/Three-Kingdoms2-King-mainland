"""Recalculate route, food and personnel evidence; prepare real browser inputs."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import shutil

from common import to_csv, to_json
from remake.campaign import digest, verified_save_content
from remake.logistics import valid_grain_receipt
from v3085_results import lines
from v3086_results import read
from v3087_observe import PROTOCOL

METRICS=('departures','transport_receptions','escort_receptions','waiting_convoy_days',
         'hunger_losses','convoy_rations','extra_above_base','grain_at_original_target')


def accounts(directory, raw):
    awarded = defaultdict(Counter)
    exposed = set()
    active = set()
    for row in raw:
        totals = Counter()
        for ident, values in row['by_convoy'].items():
            awarded[int(ident)].update(values)
            totals.update(values)
        assert dict(totals) == row['balances']
        for move in row['moves']:
            event = move['event']
            if event == 'observed_capture_during_return':
                exposed.add(move['convoy'])
            elif event == 'departure':
                assert move['id'] not in active
                active.add(move['id'])
            elif event == 'terminal':
                active.remove(move['id'])
                assert valid_grain_receipt(move['cargo_receipt'])
    end = verified_save_content(read(directory / 'end.json.gz'))['state']
    assert active == {c['id'] for c in end['extension']['logistics']['convoys']}
    groups = {}
    for group, ids in [('all', set(awarded)), ('destination_captured_during_return', exposed)]:
        ledger = Counter()
        for ident in ids:
            ledger.update(awarded[ident])
        if group == 'all':
            assert ledger == Counter(read(directory / 'run.json')['totals'])
        groups[group] = (ledger, len(ids), len(ids & active))
    return groups


def pairs(raw_root, out):
    rows = []
    for case in PROTOCOL['independent']:
        name = f"{case['scenario']}-{case['seed']}"
        before = raw_root / 'paired/control' / name
        after = raw_root / 'paired/release' / name
        assert read(before / 'opening.json.gz') == read(after / 'opening.json.gz')
        left = list(lines(before / 'turns.jsonl.gz'))
        right = list(lines(after / 'turns.jsonl.gz'))
        assert left == right and len(right) == case['turns']
        assert read(after / 'end.json.gz') == read(before / 'end.json.gz')
        unobserved = read(raw_root / 'unobserved' / name / 'result.json')
        assert unobserved['case'] == case and unobserved['matched_steps'] == len(right)
        baseline = accounts(before, left)
        measured = accounts(after, right)
        for group, (current, count, open_count) in measured.items():
            previous, old_count, old_open = baseline[group]
            assert (old_count, old_open) == (count, open_count)
            for metric in METRICS:
                rows.append(dict(case=name, cohort=group, metric=metric, baseline=previous[metric],
                    release=current[metric], difference=current[metric]-previous[metric],
                    convoys=count, open_at_end=open_count, comparable_turns=len(right)))
    to_csv(out / 'independent-comparison.csv', rows)


def movement(state,ident):
    row=next((c for c in state['extension']['logistics']['convoys'] if c['id']==ident),None)
    if row is None:return None,None
    leg=row['journeys'][-1]
    return (dict(officers=row['officers'],cargo=row['cargo'],bag=leg['supply']['remaining']),
            dict(target=row['target'],owner=state['cities'][row['target']]['owner'],route=leg['quote']['path'],
                 status=row['status'],progress=leg['supply']['route_days']))


def browser_inputs(raw,suite):
    samples=[]
    cases=[('1638-407',1638,407,'input',read(raw/'incident/continuous.json')['worlds']),
           ('226-114',226,114,'positive-input',read(raw/'diverted/result.json')['worlds'])]
    for name,ident,step,folder,turns in cases:
        target=suite/name;target.mkdir(parents=True,exist_ok=True)
        folder=raw/folder
        shutil.copyfile(folder/f'turn-{step}.json.gz',target/'before.json.gz')
        facts=dict(after=[],movement=[],rng=[],worlds=[],checksums=[],posted=[])
        for t in turns:
            state=verified_save_content(read(folder/f"turn-{t['step']}.json.gz"))['state']
            assert digest(state)==t['world']
            active,route=movement(state,ident)
            facts['after'].append(active);facts['movement'].append(route)
            facts['rng'].append(state['rng']);facts['worlds'].append(t['world']);facts['checksums'].append(t['checksum'])
        to_json(target/'result.json',facts)
        to_json(target/'browser.json',dict(checksum=turns[0]['checksum']))
        samples.append([name,ident,len(turns)])
    for name,ident in [('188-167',188),('402-338',402),('160-180',160)]:
        shutil.copytree(raw/'closure/release'/name,suite/name,dirs_exist_ok=True)
        samples.append([name,ident,2])
    to_json(suite/'samples.json',samples)


def results(raw,out):
    out.mkdir(parents=True,exist_ok=True)
    trace=read(raw/'incident/continuous.json')
    assert trace==read(raw/'incident/plain.json')==read(raw/'incident/compact.json')
    g=read(raw/'incident/gate.json')
    event=g['event']; start=event['at']
    assert start['clock']==4090 and start['calendar']==[238,6,11] and start['bag']==23
    assert start['previous']=='nanjun' and start['here'] is None and start['next']=='yiyang'
    at=g['first_node']
    assert at['clock']==4096 and at['here']=='yiyang' and at['bag']==8
    assert not g['admissible'] and not g['staged'] and g['least_cost']['shortfall']==29
    span=[r for r in trace['days'] if start['clock']<r['tick']<=at['clock']]
    assert len(span)==6 and sum(r['spent'] for r in span)==start['bag']-at['bag']==15
    assert all(r['before']['here'] is None for r in span)
    to_json(out/'decision.json',dict(base=PROTOCOL['base'],candidate_implemented=False,
        reason='No legal, affordable change at a physical node after capture.',capture=event,first_node=at,
        remaining_days=len(span),rations_to_next_node=15,cheapest=g['least_cost'],bare_shortfall=g['minimum_excluding_safety']-g['drawable'],
        options=g['offered_paths'],funded=g['admissible'],staged=g['staged']))
    to_csv(out/'daily-position.csv',[dict(tick=r['tick'],bag_before=r['before']['bag'],bag_after=r['after']['bag'],
        spent=r['spent'],node=r['after']['here'],next_node=r['after']['next'],owner_at_home=r['after']['home_owner'],
        progress=r['after']['progress'],status=r['after']['status']) for r in trace['days']])
    to_csv(out/'arrival-quotes.csv',next(p for p in trace['prices'] if p['boundary']=='arrival' and p['at']['clock']==4096)['options'])
    demo=read(raw/'diverted/result.json')
    change,=demo['changes'];dock,=demo['reception']
    end,=(r for r in demo['receipts'] if r['event']=='terminal')
    to_json(out/'funded-comparison.json',dict(convoy=226,from_node=change['quote']['at']['here'],target=change['selected'],
        carried=change['after']['bag'],quoted=change['prepaid'],travel_paid=change['after']['bag']-dock['before']['bag'],
        dock=dock,actual_delivery=end['delivered']['grain'],received=end['received_officers'],reusable_turn=end['reusable_turn']))
    pairs(raw,out)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--browser-inputs',action='store_true')
    a=parser.parse_args()
    if a.browser_inputs:browser_inputs(a.raw,a.output)
    else:results(a.raw,a.output)
