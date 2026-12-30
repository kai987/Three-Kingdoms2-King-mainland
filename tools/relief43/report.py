"""Rebuild the paired checks from archived receipts and snapshots without importing the game."""
from collections import Counter
from pathlib import Path
from statistics import median
import gzip
import json
import runpy
import sys

PLAN = json.loads(Path('docs/verification/relief43/plan.json').read_text())
prev = runpy.run_path('tools/trade34/report.py')
ref = prev['REF']
assert ref['PLAN']['economic'] == json.loads(Path(PLAN['thresholds']).read_text())['economic']
assert prev['PLAN']['turns'] == PLAN['turns']
CASES = Path(PLAN['scenarios']).read_text().splitlines()
assert len(set(CASES)) == len(CASES) == 30
targets = ['209-06', '212-06']
arms = dict(seats=['279-11'], local=['191-10', '279-11'], supply=targets, trial=targets+['207-09'],
            rescue=targets, revised=CASES)


def counts(doc):
    rows = doc['rows']
    minor = {k for k, v in rows[0]['realms'].items() if 0 < v[0] <= 2}
    c = Counter(minor=len(minor))
    for i in range(1, 6):
        c[f'loss{i}'] = len(minor - rows[36*i]['realms'].keys())
    for i, row in enumerate(rows):
        ai = row.pop('ai')
        if i:
            c['ai'] += ai
        row.pop('hungry')
        for key, (owner, unpaid, gold, grain, *_) in row['deficits'].items():
            for label, match in [('shu', owner=='shu'), ('isolated', row['realms'].get(owner,[0])[0]==1),
                                 ('shangyong', key=='shangyong')]:
                if match:
                    c[label+'Unpaid'] += unpaid
                    c[label+'Gold'] += gold
                    c[label+'Grain'] += grain
    c.update(prev['measure'](doc))
    return c


def summary(values):
    s = sum(values, Counter())
    if not s:
        return {}
    return dict(prev['rates'](s), **s, medianCpuMs=round(median(v['cpu']/v['turns'] for v in values)/1e6,4),
                medianAiMs=round(median(v['ai']/v['turns'] for v in values)/1e6,4))


def pairs(root, arm, cases):
    pooled = [[], []]
    stops, matches, failed = [], [], Counter()
    for case in cases:
        for seed in PLAN['seeds']:
            docs = []
            for name in ('control',arm):
                path = root/name/str(seed)/'24'/(case+'.json.gz')
                doc, stop = ref['read'](path,case,seed,24,PLAN['turns'])
                if stop:
                    stops.append([name,case,seed,stop])
                else:
                    docs.append(doc)
            if len(docs)!=2:
                continue
            a,b = [counts(doc) for doc in docs]
            gate = ref['economic_pair'](*docs)
            if gate['fail']:
                failed.update(gate['fail'].split(','))
            pooled[0].append(a)
            pooled[1].append(b)
            matches.append(dict(case=case,seed=seed,control=a,active=b,gate=gate,
                                sameSave=docs[0]['save']==docs[1]['save']))
    return dict(paired=len(matches),stops=stops,failed=failed,control=summary(pooled[0]),
                active=summary(pooled[1]),matches=matches)


def census(root, seed):
    suffix = '' if seed==18402 else f'-{seed}'
    hashes = json.loads((root/f'opening-digests{suffix}.json').read_text())
    rows = json.load(gzip.open(root/f'local-openings{suffix}.json.gz'))
    assert len(rows)==59 and rows.keys()==hashes.keys()
    changes = {}
    for key, cities in rows.items():
        delta = {}
        for city, row in cities.items():
            before, after = row['before'], row['after']
            assert all(after[i]>=min(before[i],row['floor'][i]) for i in (0,1))
            if before!=after:
                delta[city] = [after[i]-before[i] for i in (0,1)]
        assert all(sum(d[i] for d in delta.values())==0 for i in (0,1))
        assert bool(delta)==(hashes[key][0]!=hashes[key][1])
        if delta:
            changes[key]=delta
    assert {k.split('/')[1] for k in changes if k.startswith('full/')}==set(arms['local'])
    return dict(identical=len(rows)-len(changes), changes=changes)


if __name__=='__main__':
    root = Path(sys.argv[1])
    result = {arm:pairs(root,arm,cases) for arm,cases in arms.items()}
    result['opening'] = {seed:census(root,seed) for seed in PLAN['seeds']}
    print(json.dumps(result,sort_keys=True,indent=1))
