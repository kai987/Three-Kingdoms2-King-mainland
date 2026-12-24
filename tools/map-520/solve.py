"""Check every new painting against retained art, then against other candidates."""
from cover import b,d,base,before,rows,cover,pairs,women
import json,sys
import numpy as np
from collections import Counter

def read(p):
    return json.loads(p.read_text())

def bucket(x,y):
    return 4+int(x>=10)-int(x<=-10)+3*(int(y<=-10)-int(y>=10))

prior=rows(d.parent/'map-519'/'selection.jsonl')
target=read(d/'targets.json')
plan=read(d/'sheets.json')
assert target==sorted(set(n for s in plan.values() for n in s['ids']))
keep=sorted(set(range(1224))-set(target))
assert not any(i in keep and j in keep for i,j,x in pairs(before))
candidates={}
review=[]
pending=[]
art=read(d/'art.json')
for k,s in plan.items():
    if not (b/(k+'.npy')).exists():
        pending.append(k)
        continue
    v=np.load(b/(k+'.npy'))
    cosine=v@before[keep].T
    meta=rows(b/'measured'/(k+'.jsonl'))
    cues=read(b/(k+'.expressions.json'))
    for idx,n in enumerate(s['ids']):
        assert meta[idx]['num']==n
        reasons=[]
        if any(meta[idx]['pose']):
            x,y,roll=np.mean([m for m in meta[idx]['pose'] if m],axis=0)[:3].tolist()
            if y<=-10:reasons.append('lowered')
        else:
            x=y=roll=0
            reasons.append('unmeasured')
        cue=cues[str(n)]
        if not cue or cue[0]>.12 or cue[1]>.62:reasons.append('expression')
        if str(n) in art.get(k,{}):reasons.append(art[k][str(n)])
        sim=float(cosine[idx].max())
        if sim>=.85:reasons.append('similar to retained')
        nearest=keep[int(np.argmax(cosine[idx]))]
        entry=dict(num=n,name=base[n]['name'],key=k,x=round(x,5),y=round(y,5),cue=cue,nearest=nearest,similarity=round(sim,7),reject=reasons)
        review.append(entry)
        if reasons:continue
        cost=sim+.001*abs(y-4)+.003*max(0,abs(x)-30)+.02*cue[1]+.0004*abs(roll)
        cost+=.04*max(0,1-meta[idx]['side']/base[n]['width'])
        candidates[k,n]=(cost,x,y,v[idx])
# First place people with the fewest available alternate studies.
allowed={n:[k for k,m in candidates if m==n] for n in target}
picked={}
out=before.copy()
while allowed:
    n=min(allowed,key=lambda i:(len(allowed[i]),i))
    keys=allowed.pop(n)
    if not keys:continue
    k=min(keys,key=lambda k:candidates[k,n][0])
    picked[n]=k
    out[n]=candidates[k,n][3]
    for m in allowed:
        allowed[m]=[key for key in allowed[m] if float(out[n]@candidates[key,m][3])<.85]
for r in review:
    n,k=r['num'],r['key']
    if r['reject'] or picked.get(n)==k:continue
    sim=out@candidates[k,n][3]
    sim[list(set(target)-picked.keys())+[n]]=-1
    near=int(np.argmax(sim))
    if sim[near]>=.85:
        r.update(nearest=near,similarity=round(float(sim[near]),7))
        r['reject'].append('similar to selected')
    else:r['reject'].append('alternate')
seen={r['num'] for r in review}
missing=sorted(seen-picked.keys())
print('sheets pending',pending,'seen',len(seen),'passed',len(picked),'retry',missing)
(b/'retry.json').write_text(json.dumps(missing))
(b/'review.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in review))
for n in missing:
    r=next(r for r in reversed(review) if r['num']==n)
    print(n,base[n]['name'],r['key'],r['reject'],base[r['nearest']]['name'],round(r['similarity'],4))
if '--check' in sys.argv:sys.exit(0)
assert not pending and not missing and not pairs(out)
assert target==cover()
selection=[{**{f:r[f] for f in ['num','x','y','flip','zone']},'key':'old'} for r in prior]
for n,k in picked.items():
    _,x,y,vec=candidates[k,n]
    selection[n]=dict(num=n,x=round(x,5),y=round(y,5),key=k,zone=bucket(x,y),flip=False)
# Balance each subset, using opposite rounding when the two subsets both
# have odd counts. Flip only new art, preferring the previous orientation.
for left,right in [(0,2),(3,5)]:
    for group,round_up in [(women,0),(set(range(1220))-women,1)]:
        counts=Counter(selection[i]['zone'] for i in group)
        delta=counts[left]-(counts[left]+counts[right]+round_up)//2
        a,c=(left,right) if delta>0 else (right,left)
        movers=[i for i in target if i in group and selection[i]['zone']==a]
        movers.sort(key=lambda i:(prior[i]['zone']!=c,not prior[i]['flip'],i))
        assert len(movers)>=abs(delta)
        for n in movers[:abs(delta)]:
            r=selection[n]
            r.update(x=-r['x'],flip=True,zone=c)
    assert abs(sum(r['zone']==left for r in selection[:1220])-sum(r['zone']==right for r in selection[:1220]))<=1
print('directions',Counter(r['zone'] for r in selection[:1220]))
(d/'review.jsonl').write_bytes((b/'review.jsonl').read_bytes())
(b/'chosen.json').write_text(json.dumps(selection,indent=1)+'\n')
np.save(b/'chosen.npy',out)
