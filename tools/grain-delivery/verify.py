"""Recompute matched outcomes and acceptance checks from the archived raw files."""
import json
from pathlib import Path
import sys

root = Path(sys.argv[1] if len(sys.argv)>1 else 'docs/verification/grain-delivery')
plan = json.loads((root/'plan.json').read_text())
config = json.loads((root/'focus.json').read_text())


def load(file):
    return [json.loads(line) for line in (root/file).read_text().splitlines()]


contracts = load('contract.jsonl')
assert [c['arm'] for c in contracts] == plan['arms']
for c in contracts:
    initial, first, second = (c[k] for k in ('initial','first','second'))
    assert c['reload'] and [r['books'] for r in (initial,first,second)] == [24,23,22]
    assert initial['buyer'][0] == 41750 and initial['seller'][0] == 28000
    if c['arm'] < 2:
        assert first['buyer'][0] == 42750 and not first['open']
        continue
    bid, q = c['market'], c['diplomacy']
    route = [leg['route'] for leg in bid['cargo'][0]['legs']]
    assert q['shipping'][0] == dict(fee=31,days=179,turns=19,route=route)
    assert (q['size'],q['rate'],bid['unit'],bid['fee'],bid['days'],bid['turns']) == (100,10,10,31,179,19)
    for n,row in enumerate((first,second),1):
        assert row['buyer']==[41750,initial['buyer'][1]-41*n]
        assert row['seller']==[28000-100*n,initial['seller'][1]]
        assert row['open']==n and not row['closed']
    assert len(c['movement'])==20
    for t,row in enumerate(c['movement'],1):
        assert row['buyer'][0]==41750+200*(t>=19)
        assert row['seller'][1]==initial['seller'][1]+20*(t>=19)
        assert row['closed']==2*(t>=19) and row['open']+row['closed']==2
    assert c['movement'][-1]['freight']==62

smoke = load('observer.jsonl')
assert [(r['opening'],r['arm']) for r in smoke]==[(k,a) for k in plan['observer'] for a in plan['arms']]
for r in smoke:
    assert r['reload'] and not r.get('stop')
    assert [v['turn'] for v in r['samples']]==list(range(2,2+plan['turns']))

runs = load('focus.jsonl')
assert [(r['opening'],r['seed'],r['arm']) for r in runs]==[(k,s,a) for k,s in config['cases'] for a in config['arms']]
dates = {}
print('opening seed arm turns endGrain hungryCityTurns winterHungryCityTurns arrearsReceipts peakArrears smallAlive initialSmall dispatched diplomatic delivered returned open')
for r in runs:
    assert r['reload'] and not r.get('stop')
    timeline = [d for d,_ in r['samples']]
    assert [d[0] for d in timeline]==list(range(2,2+config['turns']))
    assert dates.setdefault((r['opening'],r['seed']),timeline)==timeline
    rows = [dict(zip(config['metrics'],values,strict=True)) for _,values in r['samples']]
    for row in rows:
        assert row['dispatched']==row['delivered']+row['returned']+row['orders']
    last=rows[-1]
    print(r['opening'],r['seed'],r['arm'],len(rows),last['grain'],sum(v['hungry'] for v in rows),
          sum(v['hungry'] for d,v in zip(timeline,rows) if d[2] in (12,1,2)),
          sum(v['arrears'] for v in rows),max(v['arrears'] for v in rows),last['small_survivors'],r['initial_small'],
          *(last[k] for k in ('dispatched','diplomatic','delivered','returned','orders')))
for locale in plan['browser']['locales']:
    ui=json.loads((root/'ui'/f'{locale}-27.json').read_text())
    assert not ui.get('failure') and not ui['errors'] and ui['shipped']
    assert ui['before']==ui['after'] and ui['focus']=='exchange' and ui['defaultMode']=='0'
    assert '41' in ui['total'] and '41' in ui['confirm'] and '19' in ui['confirm'] and '100' in ui['inbound']
    for panel in ('exchange','food'):
        assert [step['width'] for step in ui['steps'] if step['panel']==panel]==plan['browser']['widths']
    for step in ui['steps']:
        assert not step['selectWithoutLabel'] and not step['wrappedNumbers']
        assert (root/'ui/screens'/(step['name']+'.jpg')).is_file()
print('Verified',len(contracts),'contracts,',len(smoke),'smoke saves,',len(runs),'matched annual saves and both UI languages.')
