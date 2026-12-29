"""Check the archived observations for this version, not requirements for future versions."""
import json
from pathlib import Path

d = Path('docs/verification/systems-review')
def read(key):
    return json.loads((d/(key+'.json')).read_text())

rows = [json.loads(v) for v in (d/'probes.jsonl').read_text().splitlines()]
data = dict(pair for row in rows for pair in row.items())
assert len(rows)==len(data)==12
a=data['trade']
assert a['initial']==[1,41750,28000,24,0] and a['instant']==[1,42750,27000,23,0]
assert a['ordered']==[1,42750,26900,22,1] and a['actual']==a['bid']
assert a['actual']['fee']==31 and a['actual']['days']==179 and a['actual']['cash']==10
for city in ['hqTurn','regionalTurn']:
    t=data[city]
    assert t['startReload'] and t['finishReload'] and t['deliveries']==4
    assert t['closed'][:2]==[2,'city'] and t['closed'][3]==0
assert data['regionalTurn']['closed'][2]==80863 and data['hqTurn']['closed'][2]==478671
for city in ['regional','headquarters']:
    t=data[city]
    assert t['harvestAccepted']==0 and t['settlements']==1 and t['mapAloneAndWith100Convoy']==[0,100]
    assert t['initial']==t['limit']==t['final']-100
assert data['reserved']['shipped']==[2400,0,2400]
assert data['fleet']['patrol'] and data['fleet']['reports'][0]['kind']=='unpaid'
assert data['fleet']['second']==[6600,2700,0]
assert data['products']['multi']==27 and data['products']['sample']['days']==38
assert data['wind']['original']['liaodong']==data['wind']['reversed']['donglai']
assert data['service']['remaining']=={'silk':1}
assert data['return']['returned']==[50000,19991,0,4,5] and data['return']['settlements']==1
f=data['family']
assert len(f['jobs'])==5 and f['roster']==1 and not f[f['id']]['captain'] and not f[f['id']]['district']
assert f['520']['captain'] and f['520']['district']
shots=[]
for k,n in [('zh-Hant-25',15),('zh-Hant-0',11),('ja-25',15),('stress',0)]:
    doc=read(k)
    assert not doc['errors'] and 'failure' not in doc
    assert len(doc['modes'])==26 and doc['defaultMode']=='0'
    shots.extend(s['name'] for s in doc['steps'] if s['name'])
    if n:
        for w in [390,1440]:
            found={s['panel'] for s in doc['steps'] if s['width']==w and s['panel']}
            assert len(found)==n
assert sorted(shots)==sorted(p.stem for p in (d/'screens').glob('*.jpg')) and len(shots)==17
assert doc['before']!=doc['after'] and 'data-tab="front"' in doc['tabTo']
assert doc['steps'][1]['wrappedNumbers']==['11,619']*2
assert read('compare')['flags']['arrears']==21
for name,count in [('extended',156),('regression',249)]:
    text=(d/'tests'/(name+'.txt')).read_text()
    assert f'Ran {count} tests' in text and text.rstrip().endswith('OK')
assert "'100' !== '99'" in (d/'tests/extra.log').read_text()
print('Recorded 12 probes, 17 screenshots, 82 tab checks, 90 paired cases and the known test discrepancy.')
