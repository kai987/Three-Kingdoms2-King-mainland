"""Recompute the acceptance numbers directly from paired observations."""
import gzip
import json
import os
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

V = Path(os.environ.get('ENGINE_EVIDENCE','docs/verification/engine80'))
INPUT = Path('docs/verification/engine80')
ARMS = ('control','candidate')


def read(file):
    return json.loads((V/file).read_bytes())


def comparison(values):
    a,b = values
    return f'{a:.1f} → {b:.1f} ms ({(b/a-1)*100:+.2f}%)'


def native():
    rows = [json.loads(s) for s in (V/'native.jsonl').read_bytes().splitlines()]
    assert len(rows) == 84
    means = []
    for case,target in enumerate((99,180)):
        rounds = []
        for i in range(3):
            pair = [[r for r in rows if r['trial']==i and r['arm']==arm and r['case']==case] for arm in ARMS]
            for a,b in zip(*pair,strict=True):
                assert all(a[k]==b[k] for k in ('turn','save','view','warmup'))
            assert [r['turn'] for r in pair[0]] == list(range(target,target+7))
            assert [r['warmup'] for r in pair[0]] == [True]+[False]*6
            rounds.append([[mean(r[k] for r in arm[1:])/1e6 for arm in pair] for k in ('ns','ai_ns')])
        elapsed,ai = [[median(group) for group in zip(*metric)] for metric in zip(*rounds)]
        print('native',target,comparison(elapsed),'AI',comparison(ai))
        means.append(elapsed)
        assert elapsed[1] <= elapsed[0]*1.05
    combined = list(map(mean,zip(*means)))
    print('native average',comparison(combined))
    assert combined[1]<combined[0]


def browser(path,target,mode,blocked=False):
    doc = read(path+f'paired-{target}-{mode}.json')
    assert doc['save']==sha256(gzip.decompress((INPUT/f'turn{target}.json.gz').read_bytes())).hexdigest()
    assert not any(doc[a]['errors'] for a in ARMS)
    assert len(doc['rows'])==(2 if blocked else 6)
    for i,r in enumerate(doc['rows']):
        assert r['candidate']['turn']==target+i
        assert all(r['candidate'][k]==r['control'][k] for k in ('view','save','turn'))
    batches=[b for r in doc['rows'] for b in r['batches']]
    if blocked:
        assert doc['blocked'] and batches==[False]
    elif mode=='iphone':
        assert 'iPhone' in doc['options']['userAgent'] and not batches and not doc['candidate']['helpers']
    else:
        assert all(batches) and (batches or target==180)
    stats=[[mean(r[a][field] for r in doc['rows']) for a in ARMS] for field in ('ms','ai')]
    print(path+mode,target,comparison(stats[0]),'AI',comparison(stats[1]),'helper',sum(batches),'/',len(batches))
    return stats


def tactical():
    rows=list(map(json.loads,(V/'battle.jsonl').read_bytes().splitlines()))
    assert len(rows)==60
    for a,b in zip(rows[:30],rows[30:],strict=True):
        assert all(a[k]==b[k] for k in ('trial','side','points','count','digest'))
    print('battle',comparison([mean(r['ns'] for r in rows if r['arm']==a and r['trial'])/1e6 for a in ARMS]))


def quality():
    images=read('quality.json')
    assert len(images)==4
    count=0
    for old,new in zip(images[::2],images[1::2]):
        assert old['snapshots']==new['snapshots'] and old['final']==new['final']
        assert not old['errors'] and not new['errors']
        assert old['scroll']==new['scroll']==[0,0]
        assert all(abs(x-u)<=1 and abs(y-v)<=1 for x,y,u,v,_ in new['positions'])
        count+=sum(len(s['layers']) for s in old['snapshots'])
    assert count>=20
    print('identical layers',count)


if __name__=='__main__':
    quality()
    tactical()
    native()
    if (V/'fallback/paired-99-desktop.json').exists():
        for mode in ('desktop','touch','iphone'):
            if mode=='iphone' and not (V/'paired-99-iphone.json').exists():
                continue  # The original, pre-iOS fix experiment.
            result=[browser('',t,mode) for t in (99,180)]
            print(mode,'average',*[comparison(list(map(mean,zip(*metric)))) for metric in zip(*result)])
        browser('fallback/',99,'desktop',True)
    if (V/'map.json').exists():
        frames=read('map.json')
        assert not frames['errors']
        for r in frames['summary']:
            print(r['width'],'P95',r['p95'],'FPS',r['fps'],'main ms',r['task'])
            assert r['p95'][1]<=r['p95'][0]+17 and r['zoomWrites'][1]<=r['zoomWrites'][0]
    if (V/'start.json').exists():
        boot=read('start.json')
        assert not boot['errors'] and len(boot['rows'])==12
        for width in (2560,440):
            rows=[[r for r in boot['rows'] if r['width']==width and r['arm']==a] for a in ('base','optimized')]
            print(width,'start, map',*[comparison([median(r[f] for r in arm) for arm in rows])
                                         for f in ('enabledMs','mapMs')])

    if (V/'scenes.json').exists():
        scenes=read('scenes.json')
        assert not scenes['errors'] and len(scenes['results'])==4
        assert all(r['tap']=='henan' and r['overflow']==0 for r in scenes['results'])
        assert any(r['engine']=='webkit' for r in scenes['results'])
        assert any(not r['layers'] for r in scenes['results'])
        print('scenes',len(scenes['results']))

    if (V/'trace-atlas.txt').exists():
        requests=[line.split('"GET ')[1].split('?')[0] for line in (V/'trace-atlas.txt').read_text().splitlines()]
        for arm in ARMS:
            folder='new' if arm=='candidate' else 'control'
            data=read(f'atlas-{folder}.json')
            assert not data['errors'] and len(data['results'])==1
            row=data['results'][0]
            assert row['tap']=='henan' and row['aligned'] and row['originalOverview']
            assert all(e['status']==200 for e in row['responses'])
            urls=[p for p in requests if p.startswith('/'+folder+'/')]
            assert urls and len(urls)==len(set(urls))
            assert set(urls)==set(row['overviews'])
            if data['exit']:
                assert 'AssertionError' in data['error'][0] and len(row['overviews'])>len(urls)
                assert all(e['sw'] for e in row['responses'] if row['overviews'].count(e['path'])>1)
            print('WebKit static',arm,'scene exit',data['exit'],'responses',len(row['overviews']),'GET',len(urls))
