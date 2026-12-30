"""Recompute the full roster and women's subset, including cross-costume comparisons."""
from pathlib import Path
from collections import Counter
import sys, hashlib, json
import numpy as np
d=Path('docs/verification/map-520')
old=d.parent/'map-519'
b=Path('build/m520')
def read(p):
    return json.loads(p.read_text())
def records(p):
    return list(map(json.loads,p.read_text().splitlines()))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def write_rows(p,data):
    p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data))
def angles(row,flip):
    x,y=np.mean([v[:2] for v in row['pose'] if v],axis=0).tolist()
    if flip:x=-x
    return 4+(x>=10)-(x<=-10)+3*((y<=-10)-(y>=10))
def excessive(c):
    return not c or c[0]>.12 or c[1]>.62
def stats(a,mask):
    values=a[mask]
    return dict(pairs=len(values),max=round(float(values.max()),7),
                at_080=int((values>=.80).sum()),at_085=int((values>=.85).sum()))
def nearest(a,c,scope):
    allowed=scope|scope.T
    scores=np.where(allowed,c,-np.inf)
    edges={tuple(sorted((int(i),int(np.argmax(scores[i])))))
           for i in np.flatnonzero(allowed.any(axis=1))}
    return [[i,j,round(float(a[i,j]),7),round(float(c[i,j]),7)]
            for i,j in sorted(edges,key=lambda p:(-c[p],p))]
def verify(index):
    before=records(old/'selection.jsonl')
    base=records(d/'baseline.jsonl')
    after=records(d/'selection.jsonl')
    prior=records(old/'after.jsonl')
    plan=read(d/'sheets.json')
    targets=read(d/'targets.json')
    reviewed=records(d/'review.jsonl')
    assert set(plan)==set(read(d/'prompts.json'))
    assert targets==sorted({j for sheet in plan.values() for j in sheet['ids']})
    assert len(targets)==327 and max(targets)<1220
    assert len({a['id'] for a in after})==len({a['sha'] for a in after})==len(base)==1224
    women=[r['num'] for r in base if r['review'] in ('women','additional')]
    assert len(women)==55 and len(set(women)&set(targets))==25
    assert {base[i]['id'] for i in women}=={r['person_id'] for r in read(Path('art/portraits/plan.json'))['female_art_direction']['people']}|{'san14-candidate-0318','historical-goguryeo-queen-u','world-yamatai-chief'}
    cues=dict(records(old/'expressions.jsonl'))
    cues.update({r['num']:r['cue'] for r in records(old/'review.jsonl') if not r['reject']})
    meta={}
    v=np.load(old/'after.npy',allow_pickle=False)
    out=v.copy() if index else np.load(d/'after.npy',allow_pickle=False)
    if index:assert np.array_equal(v,np.load(b/'before.npy'))
    accepted={r['num']:r for r in reviewed if not r['reject']}
    assert sorted(accepted)==targets and len(accepted)==sum(not r['reject'] for r in reviewed)
    for key,sheet in plan.items():
        boundary=read((b/'meta' if index else d/'boundaries')/(key+'.json'))
        data=records((b/'measured' if index else d/'measurements')/(key+'.jsonl'))
        if index:
            assert sha(b/'raw'/(key+'.png'))==boundary['sha']
            matrix=np.load(b/(key+'.npy'))
        for j,(n,t,m) in enumerate(zip(sheet['ids'],boundary['tiles'],data,strict=True)):
            assert n==t['num']==m['num'] and base[n]['id']==t['id'] and m['sha']==t['hash']
            meta[key,n]=m
            if index and accepted[n]['key']==key:out[n]=matrix[j]
    assert len(meta)==len(reviewed) and set(meta)=={(r['key'],r['num']) for r in reviewed}
    actual=[]
    for n,(s,r,p,m) in enumerate(zip(base,after,before,prior,strict=True)):
        assert n==s['num']==r['num']==p['num']==m['num']
        assert s['name']==r['name']==p['name'] and p['id']==r['id']==s['id']+('@royal' if n>=1220 else '')
        assert m['sha']==p['sha']
        if n in accepted:
            assert r['key']==accepted[n]['key'] and r['sha']!=p['sha']
            m=meta[r['key'],n]
            cues[n]=accepted[n]['cue']
        else:
            assert r['key']=='old' and p['frame']==r['frame'] and np.array_equal(out[n],v[n])
        assert r['sha']==m['sha']==sha(Path('game'+s['path']))
        assert r['frame'][3]==int(r['flip']) and r['zone']==angles(m,r['flip'])<6
        assert 0<=r['offset']<.05 and r['margin']>0 and not excessive(cues[n])
        actual.append(m)
    assert out.shape==v.shape==(1224,128)
    assert np.max(np.abs(np.linalg.norm(out,axis=1)-1))<1e-5
    ids=np.array([r['id'] for r in base])
    mask=np.triu(ids[:,None]!=ids[None,:],1)
    normal=mask.copy()
    normal[:,1220:]=False
    female=mask&np.isin(np.arange(len(ids)),women)[:,None]&np.isin(np.arange(len(ids)),women)[None,:]
    assert (mask.sum(),normal.sum(),female.sum())==(748472,743590,1485)
    a=v@v.T
    c=out@out.T
    assert (a[normal]>=.85).sum()==1472 and (a[mask]>=.85).sum()==1475
    assert not np.any(c[mask]>=.85)
    pairs=[[int(i),int(j),round(float(a[i,j]),7),round(float(c[i,j]),7)] for i,j in np.argwhere(mask&(a>=.85))]
    pairs.sort(key=lambda p:(-p[2],p[0],p[1]))
    assert all(i in targets or j in targets for i,j,_,_ in pairs)
    comparisons=dict(pairs=pairs,nearest=nearest(a,c,mask),womenNear=nearest(a,c,female))
    if index:
        assert np.array_equal(out,np.load(b/'chosen.npy'))
        np.save(b/'after.npy',out)
        write_rows(b/'after.jsonl',actual)
        (d/'pairs.json').write_text(json.dumps(comparisons,separators=(',',':'))+'\n')
    else:
        assert actual==records(d/'after.jsonl')
        saved=read(d/'pairs.json')
        for key,group in comparisons.items():
            assert np.allclose(group,saved[key],rtol=0,atol=1e-6)
        live=read(d/'browser.json')
        assert live['count']==1224 and live['max']<.05 and live['margin']>0
    counts=Counter(r['zone'] for r in after[:1220])
    female_counts=Counter(after[i]['zone'] for i in women)
    for group in (counts,female_counts):
        assert abs(group[0]-group[2])<=1 and abs(group[3]-group[5])<=1
    result=dict(total=len(after),changed=len(targets),women_changed=25,candidates=len(meta),unmatched=0,
        women_directions=[female_counts[i] for i in range(9)],
        directions=[counts[i] for i in range(9)],max_offset=max(r['offset'] for r in after),
        single=[r['num'] for r in actual if not all(r['pose'])])
    for name,scope in [('regular',normal),('women',female),('all_distinct',mask)]:
        result[name]=dict(before=stats(a,scope),after=stats(c,scope))
    print(json.dumps(result,indent=2))
if __name__=='__main__':verify(sys.argv[1:]==['--index'])
