"""Recompute the study from committed turn, meal, receipt and browser records."""
import argparse
from collections import Counter, defaultdict
from itertools import zip_longest
import math
from pathlib import Path
import gzip
import json

from common import to_csv, to_json
from remake.campaign import digest
from v3085_campaign import PROTOCOL


def lines(path):
    with gzip.open(path, 'rt', encoding='utf8') as stream:
        for line in stream:
            yield json.loads(line)


def percentile(sample, p):
    return sorted(sample)[math.ceil(len(sample)*p)-1]


def identity(case, row):
    return dict(case=case, step=row['step'], date=row['after'])


def summarize(directory, reports):
    case = directory.name
    run = json.loads((directory/'run.json').read_text())
    live = set()
    cpu = []
    costs = Counter()
    open_ages = []
    still = {}
    peak_still = {}
    end_events = {}
    first = {}
    month = {}
    previous = {}
    longest = 0
    terminal = None
    for row, meals in zip_longest(lines(directory/'turns.jsonl.gz'), lines(directory/'meals.jsonl.gz')):
        assert row and meals is not None and digest(meals) == row['meals'] and digest(row['moves']) == row['receipts']
        terminal = row
        cpu.append(row['cpu'])
        reconstructed = Counter()
        for kind, unit, owner, tick, due, paid, missing, lost in meals:
            assert due - paid == missing
            reconstructed.update({kind+'_required_grain':due, kind+'_paid_grain':paid,
                                  kind+'_missing_grain':missing, kind+'_losses':lost})
            if kind == 'city':
                reconstructed['short_city_turns'] += int(missing>0)
                key = (*row['before'][:2], unit, owner)
                if key not in month:
                    month[key] = Counter()
                month[key].update(dict(required=due, paid=paid, missing=missing, short_turns=int(missing>0)))
        assert all(row['totals'].get(k, 0)==v for k,v in reconstructed.items())
        costs.update(row['totals'])
        for move in row['moves']:
            key = str(move['id'])
            if move['event']=='departure':
                assert key not in first
                first[key]=row['step']
                live.add(key)
            elif move['event']=='terminal':
                live.remove(key)
                end_events[key]=move
        assert live == set(row['convoys']), (case,row['step'],live.symmetric_difference(row['convoys']))
        escorts = [i for convoy in row['convoys'].values() for i in convoy['escorts']]
        assigned = escorts + [w['escort'] for w in row['wharves']] + [
            officer for march in row['marches'] for officer in march['officers']]
        assert len(assigned)==len(set(assigned)), (case,row['step'],'duplicate personnel')
        assert all(p['army'] in {m['id'] for m in row['marches']} for p in row['staging'])
        current = {}
        open_ages = []
        for key, order in row['convoys'].items():
            signature = (order['leg'], order['progress'], order['status'], order['reason'],order['destination'])
            current[key]=signature
            still[key] = still.get(key,0)+1 if previous.get(key)==signature else 1
            if still[key]>peak_still.get(key,(0,))[0]:
                peak_still[key]=(still[key],row['step'],dict(order))
            age = row['step']+1-order['start']
            longest=max(longest,age)
            open_ages.append(age)
        previous=current
        reports['turn-resources'].append(dict(**identity(case,row), cpu_s=row['cpu'],
              active_convoys=len(live), oldest_age=max(open_ages,default=0), total_age=sum(open_ages),
              convoy_escorts=len(escorts), wharf_escorts=len(row['wharves']),
              march_officers=sum(len(m['officers']) for m in row['marches']),
              staging_grain=sum(p['grain'] for p in row['staging']),
              reserved_dispatch_grain=sum(p['grain'] for p in row['granary']),
              city_missing=row['totals'].get('city_missing_grain',0),
              march_losses=row['totals'].get('march_losses',0),convoy_losses=row['totals'].get('convoy_losses',0)))
    for (year,m,city,owner), data in sorted(month.items()):
        reports['monthly-cities'].append(dict(case=case,year=year,month=m,city=city,owner=owner,**data))
    for key, (duration, at, order) in peak_still.items():
        if duration<18:
            continue
        end=end_events.get(key,{})
        reports['stationary-convoys'].append(dict(case=case,id=key,opened=first[key],consecutive_turns=duration,
              through_step=at,source=order['source'],end_of_leg=order['destination'],city_owner=order['destination_owner'],
              owner=order['owner'],reason=order['reason'],status=order['status'],leg=order['leg'],
              progress=order['progress'],distance=order['distance'],escorts=order['escorts'],cargo=order['cargo'],
              terminal=end.get('outcome','open'),return_city=end.get('city'),returned_officers=end.get('received_officers')))
    return dict(case=case, steps=len(cpu), phase=run['phase'], native_p50_s=percentile(cpu,.5),
                native_p95_s=percentile(cpu,.95), native_max_s=max(cpu), max_age=longest,
                departures=len(first),terminals=len(end_events),open=len(live),boundary_total_age=sum(open_ages),
                boundary_escorts=sum(len(x['escorts']) for x in terminal['convoys'].values()),**{
                    k:costs[k] for k in ('city_required_grain','city_paid_grain','city_missing_grain','short_city_turns',
                          'march_required_grain','march_missing_grain','march_losses','convoy_missing_grain','convoy_losses')})


def select(rows):
    if len(rows)!=len(PROTOCOL['seeds'])*len(PROTOCOL['scenarios']):
        raise ValueError('Selection requires every registered five-year run')
    backlog=min(rows,key=lambda r:(-r['boundary_total_age'],r['case']))
    slow=min((r for r in rows if r!=backlog),key=lambda r:(-r['native_p95_s'],r['case']))
    return [backlog['case'], slow['case']]


def compare(a,b,begin,end):
    left=(r for r in lines(a/'turns.jsonl.gz') if begin<r['step']<=end)
    right=(r for r in lines(b/'turns.jsonl.gz') if begin<r['step']<=end)
    checked=0
    for l,r in zip_longest(left,right):
        assert l and r and l['step']==r['step']
        for key in ('world','rng','meals','receipts','phase','after','convoys','staging','granary','marches','wharves'):
            if l[key]!=r[key]:
                raise ValueError(f"{a.name} step {l['step']}: {key} diverged")
        checked+=1
    assert checked==end-begin
    return dict(case=a.name,start_after=begin,through=end,identical_turns=checked)


def execute(root, output):
    output.mkdir(parents=True, exist_ok=True)
    selections=[]
    for stage in ('screen','long'):
        if not (root/stage).exists():
            continue
        reports=defaultdict(list)
        rows=[summarize(d,reports) for d in sorted((root/stage).iterdir())]
        to_csv(output/f'{stage}-campaigns.csv', rows)
        for label, data in reports.items():
            if data:
                to_csv(output/f'{stage}-{label}.csv', data)
        if stage=='screen':
            selections=select(rows)
            to_json(output/'selected.json',selections)
        elif (root/'resumed').is_dir():
            equivalence=[]
            for row in rows:
                case=row['case']
                a=root/'long'/case
                equivalence.append(compare(a,root/'screen'/case,0,min(180,row['steps'])))
                equivalence.append(compare(a,root/'resumed'/case,180,row['steps']))
            to_csv(output/'resume-equivalence.csv',equivalence)
    samples=[]
    for case in selections:
        for stage, offsets in [('screen',PROTOCOL['browser_year_offsets']), ('long',[9,19])]:
            directory=root/stage/case
            if not directory.exists():
                continue
            for f in sorted(directory.glob('turn-*.json.gz')):
                header=json.loads(gzip.decompress(f.read_bytes()))['state']
                offset=header['year']-int(case[:3])
                if (offset in offsets and [header['month'],header['day']] in PROTOCOL['browser_windows']
                        and header['phase']!='finished'):
                    samples.append(dict(case=case,file=str(f),period=offset+1,repeats=PROTOCOL['browser_repeats']))
    to_json(output/'browser-sample-manifest.json',samples)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    execute(args.raw,args.output)
