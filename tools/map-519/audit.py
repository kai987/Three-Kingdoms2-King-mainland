"""Verify installed files against measured WebP bytes, reusing identical images only."""
import json,hashlib
from pathlib import Path
from collections import Counter
import numpy as np
import sys

b=Path('build/m519')
d=Path('docs/verification/map-519')
old=d.parent/'map-518'
def read(file):
    return json.loads(Path(file).read_text())
def lines(file):
    return list(map(json.loads,file.read_text().splitlines()))
def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()
def counts(seq):
    freq=Counter(r['zone'] for r in seq)
    return [freq[k] for k in range(9)]
def summarize(features):
    assert features.shape==(1224,128)
    a=features[:1220]@features[:1220].T
    top=np.triu(a,1)
    pairs=[[int(i),int(j),round(float(a[i,j]),6)] for i,j in np.argwhere(top>=.90)]
    return dict(n=1220*1219//2,max=round(float(top.max()),6),
                at_088=int((top>=.88).sum()),at_090=len(pairs)),pairs
def cue_count(data):
    return sum(1 for c in data if c and (c[0]>.12 or c[1]>.62))
def zone(pose,flip):
    x,y=map(float,np.mean([v for v in pose if v],axis=0)[:2])
    if flip:x=-x
    return 4+(x>=10)-(x<=-10)+3*((y<=-10)-(y>=10))
def verify(write):
    root=b if write else d
    base=lines(d/'baseline.jsonl')
    prior=lines(old/'selection.jsonl')
    src=lines(old/'after.jsonl')
    selection=lines(d/'selection.jsonl')
    brief=read(d/'sheets.json')
    seen=lines(d/'review.jsonl')
    assert set(brief)==set(read(d/'prompts.json'))
    art={r['person_id'] for r in read('art/portraits/plan.json')['female_art_direction']['people']}
    assert {p['id'] for p in base if p['review']=='women'}==art and len(art)==52
    assert {p['name'] for p in base if p['review']=='additional'}=={'蔡琰','于氏','邪馬臺國主'}
    assert len({p['id'] for p in selection})==len({p['sha'] for p in selection})==1224
    before=np.load(root/'before.npy',allow_pickle=False)
    assert before.shape==(1224,128)
    features=before.copy()
    metrics={}
    by_key={}
    images={}
    for key,sheet in brief.items():
        meta=read((b/'meta' if write else d/'boundaries')/(key+'.json'))
        tiledata=lines((b/'measured' if write else d/'measurements')/(key+'.jsonl'))
        if write:
            assert meta['sha']==sha(b/'raw'/(key+'.png'))
            images[key]=np.load(b/(key+'.npy'),allow_pickle=False)
        assert [r['num'] for r in tiledata]==sheet['ids']
        for n,(m,p) in enumerate(zip(meta['tiles'],tiledata,strict=True)):
            j=p['num']
            assert p['sha']==m['hash'] and m['id']==base[j]['id'] and m['num']==j
            metrics[key,j]=p
            by_key[key,j]=n
    assert len(metrics)==len(seen)==196
    assert set(metrics)=={(r['key'],r['num']) for r in seen}
    accepted={r['num']:r for r in seen if not r['reject']}
    assert len(accepted)==180 and set(accepted)=={j for _,j in metrics}
    cues=dict(lines(root/'expressions.jsonl'))
    assert set(cues)==set(range(1224)) and all(cues.values())
    old_cues=cue_count(cues.values())
    actual=[]
    for j,(s,t,pre,row) in enumerate(zip(base,selection,prior,src,strict=True)):
        assert s['num']==t['num']==pre['num']==j and s['name']==t['name']==pre['name']
        assert s['id']+('@royal' if j>=1220 else '')==t['id']==pre['id']
        assert row['sha']==pre['sha']
        if j in accepted:
            key=t['key']
            assert key==accepted[j]['key']
            cues[j]=accepted[j]['cue']
            assert cues[j] and not cue_count([cues[j]])
            row=metrics[key,j]
            assert row['sha']!=pre['sha']
            if write:features[j]=images[key][by_key[key,j]]
        else:
            assert t['key']=='old' and t['frame']==pre['frame']
        assert t['sha']==row['sha']==sha(Path('game'+s['path']))
        assert zone(row['pose'],t['flip'])==t['zone']<6
        assert t['frame'][3]==int(t['flip'])
        assert 0<=t['offset']<.05 and t['margin']>0
        actual.append(row)
    if write:
        (b/'after.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in actual))
        assert np.allclose(features,np.load(b/'chosen.npy'))
        np.save(b/'after.npy',features)
    else:
        assert actual==lines(d/'after.jsonl')
        features=np.load(d/'after.npy',allow_pickle=False)
        live=read(d/'browser.json')
        assert live['count']==1224 and live['max']<.05 and live['margin']>0
    before_summary,pairs=summarize(before)
    after_summary,unresolved=summarize(features)
    assert len(pairs)==128 and not unresolved and after_summary['max']<before_summary['max']
    assert old_cues>cue_count(cues.values())
    for i,j,_ in pairs:assert i in accepted or j in accepted
    if write:
        (d/'pairs.json').write_text(json.dumps([[i,j,x,round(float(features[i]@features[j]),6)] for i,j,x in pairs],indent=1)+'\n')
    else:
        recorded=read(d/'pairs.json')
        assert [p[:3] for p in recorded]==pairs
        for i,j,x,y in recorded:
            assert abs(x-float(before[i]@before[j]))<2e-6 and abs(y-float(features[i]@features[j]))<2e-6
    retained=[j for j in range(1224) if j not in accepted]
    assert np.array_equal(features[retained],before[retained])
    assert all(abs(np.linalg.norm(arr,axis=1)-1).max()<1e-5 for arr in (before,features))
    assert cue_count(cues.values())==0
    print(json.dumps(dict(total=len(selection),changed=len(accepted),candidates=len(seen),directions=counts(selection[:1220]),royal=counts(selection[1220:]),before=before_summary,after=after_summary,cues=[old_cues,cue_count(cues.values())],single=[r['num'] for r in actual if not all(r['pose'])],max_offset=max(r['offset'] for r in selection)),indent=2))
if __name__=='__main__':
    verify(sys.argv[1:]==['--index'])
