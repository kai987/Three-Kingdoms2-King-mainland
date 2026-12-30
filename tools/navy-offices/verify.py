"""Recompute technical acceptance from the saved observations and local tests."""
from pathlib import Path
import json
import sys

root = Path(sys.argv[1] if len(sys.argv)>1 else 'docs/verification/navy-offices')
plan = json.loads((root/'plan.json').read_text())


def rows(filename):
    return [json.loads(line) for line in (root/filename).read_text().splitlines()]


cases = rows('observer.jsonl')
keys = {(r['opening'],r['seed'],r['arm']) for r in cases}
expected = {(opening,seed,arm) for opening,seed in plan['cases'] for arm in plan['stages']}
assert keys == expected and len(keys)==len(cases)
assert all(r.get('reload') and 'stop' not in r and len(r['sha256'])==64 and
           [s['turn'] for s in r['samples']]==list(range(2,2+plan['turns'])) for r in cases)
for opening, seed in plan['cases']:
    batch = [r for r in cases if r['opening']==opening and r['seed']==seed]
    print(opening,'end grain by stage',[(r['arm'],r['samples'][-1]['grain']) for r in batch])
    # 23 changes the AI military chief pool. Measure the change across that
    # boundary separately from dispatch accounting and player-only permissions.
    by_stage = {r['arm']:r['samples'] for r in batch}
    assert by_stage[21]==by_stage[22] and by_stage[23]==by_stage[24]
    assert all(not s['clerk_chiefs'] for s in by_stage[23])
    print('23 minus 22 grain', [b['grain']-a['grain'] for a,b in zip(by_stage[22],by_stage[23])])

samples = rows('probe.jsonl')
assert len(samples)==6 and all('stop' not in r for r in samples)
p = {(r['probe'], r['stage']):r for r in samples}
old, new = p['fleet',21],p['fleet',22]
assert old['patrol'] and not new['patrol'] and new['report']['kind']=='unpaid'
assert old['route']==new['route']=='fuling:badong:river' and new['days']==15
initial, loaded, midway, arrived = new['samples']
assert loaded['cargo']==loaded['incoming']==midway['incoming']==2200
assert initial['source']-loaded['source']==loaded['cargo']+loaded['stores']==2232
assert arrived['target']-initial['target']==2200 and not arrived['incoming']
assert arrived['source']==midway['source']+8800 and midway['stores']==16
for i,row in enumerate(new['samples']):
    expected_total = initial['source']+initial['target']+(8800 if i==3 else 0)-max(0,i-1)*16
    assert sum(row[k] for k in ('source','target','cargo','stores'))==expected_total
for arm in (22,23):
    r = p['family',arm]
    assert not r['early'] and r['count']==1 and r['reload'] and len(r['jobs'])==5
    assert r['command']==r['district']==(arm==23)
assert p['family',22]['child']==p['family',23]['child']
assert p['mandates',23]['first']==60
r = p['mandates',24]
assert r['regular']==r['first']==r['books']==0 and r['second']==60 and r['stock']=={'silk':1}
assert r['report']['shujun']['payroll']=={'silk':3}
print('Matched openings, saves, cargo, patrols, child and sales passed')
for locale in plan['browser']:
    name = locale+'-30'
    ui = json.loads((root/'browser'/f'{name}.json').read_text())
    assert ui['id']==name and not ui['errors'] and 'failure' not in ui
    assert ui['defaultMode']=='0' and '㉔' in ui['modes'][-1]
    assert ui['available']==[41750,41581,41750]
    assert all(n in ui['quote'] for n in ('137','32','169'))
    assert [s['panel'] for s in ui['steps']]==['delegate','navy','navy','delegate']
    for screen in ui['steps']:
        assert screen['pageWidth']<=screen['width'] and not screen['selectWithoutLabel']
        assert (root/'browser/screens'/(screen['name']+'.jpg')).stat().st_size>0
    print(name,'delegation, cargo and return passed')
modules = [f for r in rows('registry.txt') for f in r['files']]
assert len(set(modules))==len(modules) and 'tests/test_remake_operations.py' in modules
for file in ('regression.txt','technical.txt','ci-web.txt'):
    log = (root/file).read_text()
    assert log.strip().endswith('OK') and not any(line.endswith(('... FAIL','... ERROR')) for line in log.splitlines())
assert 'test_patrol_cannot_override_break_in_relations' in (root/'technical.txt').read_text()
assert json.loads((root/'campaigns.txt').read_text())['check']
print('No unmatched samples or early stops in the accepted runs')
