"""Verify every timed sample before aggregating per scenario, then per client."""
import gzip
import json
import os
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

V = Path(os.environ.get('ENGINE_EVIDENCE', 'docs/verification/engine81'))
INPUT = Path('docs/verification/engine80')
ARMS = ('control', 'candidate')
START = (99, 180)


def read(path):
    return json.loads((V/path).read_bytes())


def show(name, columns):
    print(name, '  '.join(f'{k} {a:.1f} → {b:.1f} ({(b/a-1)*100:+.2f}%)'
                           for k, (a,b) in columns.items()))


def average(label, cases):
    overall = {k: list(map(mean, zip(*(c[k] for c in cases)))) for k in cases[0]}
    show(label, overall)
    control, candidate = overall['turn']
    assert candidate < control and all(c['turn'][1] <= c['turn'][0]*1.05 for c in cases)


def native(path='native.jsonl', trials=3):
    data = [json.loads(line) for line in (V/path).read_bytes().splitlines()]
    assert len(data) == 28*trials
    cases = []
    for index, start in enumerate(START):
        fields = {'turn':'ns', 'AI':'ai_ns', 'view':'view_ns'}
        values = {k:[] for k in fields}
        for i in range(trials):
            pair = [[r for r in data if r['trial']==i and r['arm']==arm and r['case']==index] for arm in ARMS]
            assert [r['turn'] for r in pair[0]] == list(range(start,start+7))
            assert [r['warmup'] for r in pair[0]] == [True]+[False]*6
            for a,b in zip(*pair,strict=True):
                assert all(a[k]==b[k] for k in ('turn','save','view','warmup'))
            for name,k in fields.items():
                values[name].append([mean(r[k] for r in arm[1:])/1e6 for arm in pair])
        cases.append({name:list(map(median,zip(*rows))) for name,rows in values.items()})
        show(f'{path} {start}',cases[-1])
    if trials==3:
        average('native',cases)


def browser(start,mode,blocked=False):
    prefix = 'fallback/' if blocked else ''
    doc = read(f'{prefix}paired-{start}-{mode}.json')
    assert doc['save']==sha256(gzip.decompress((INPUT/f'turn{start}.json.gz').read_bytes())).hexdigest()
    assert not any(doc[a]['errors'] for a in ARMS)
    assert len(doc['rows'])==(2 if blocked else 6)
    for i,r in enumerate(doc['rows']):
        assert r['candidate']['turn']==start+i and r['index']==i
        assert all(r['candidate'][k]==r['control'][k] for k in ('view','save','turn'))
    batches=[b for r in doc['rows'] for b in r['batches']]
    if blocked:
        assert doc['blocked'] and batches and not any(batches)
    elif mode=='iphone':
        assert 'iPhone' in doc['options']['userAgent'] and not batches and not doc['candidate']['helpers']
    else:
        assert batches and all(batches)
    fields={'turn':'ms','AI':'ai','view':'viewMs','render':'drawMs'}
    stats={k:[mean(r[a][field] for r in doc['rows']) for a in ARMS] for k,field in fields.items()}
    show(f'{prefix}{mode} {start} ({sum(batches)}/{len(batches)})',stats)
    return stats


def quality():
    images=read('quality.json')
    assert len(images)==4
    count=0
    for old,new in zip(images[::2],images[1::2]):
        assert old['snapshots']==new['snapshots'] and old['final']==new['final']
        assert not old['errors'] and not new['errors']
        assert old['scroll']==new['scroll']==[0,0]
        assert all(abs(x-u)<=1 and abs(y-v)<=1 and native for x,y,u,v,native in new['positions'])
        count+=sum(len(s['layers']) for s in old['snapshots'])
    assets=read('artifacts.json')
    assert count>=20
    for k in ('art_count','art_sha256'):
        assert assets['control'][k]==assets['new'][k]
    print('identical layers',count,'identical assets',assets['new']['art_count'])


if __name__=='__main__':
    for i in range(1,4):
        if (V/f'phase{i}.jsonl').exists():
            native(f'phase{i}.jsonl',1)
    quality()
    native()
    for mode in ('desktop','touch','iphone'):
        average(mode,[browser(start,mode) for start in START])
    browser(99,'desktop',True)
