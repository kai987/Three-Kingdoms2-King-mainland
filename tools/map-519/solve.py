"""Replace only reviewed identities. Compare every decision to the entire roster."""
from pathlib import Path
from collections import Counter
import json,sys
import numpy as np

b=Path('build/m519')
d=Path('docs/verification/map-519')
old=d.parent/'map-518'
def read(p):
    return json.loads(p.read_text())
def rows(p):
    return list(map(json.loads,p.read_text().splitlines()))
def mean(v):
    return np.mean([p for p in v if p],axis=0)
def bucket(x,y):
    return 4+int(x>=10)-int(x<=-10)+3*(int(y<=-10)-int(y>=10))
prior=rows(old/'selection.jsonl')
base=rows(d/'baseline.jsonl')
plan=read(d/'sheets.json')
ids=sorted({n for p in plan.values() for n in p['ids']})
before=np.load(b/'before.npy')
assert before.shape==(1224,128) and max(ids)<1220
labels=[r['name'] for r in prior]
def pairs(v):
    a=np.triu(v[:1220]@v[:1220].T,1)
    return sorted([[int(i),int(j),round(float(a[i,j]),6)] for i,j in np.argwhere(a>=.9)],key=lambda p:-p[2])
original=pairs(before)
assert len(original)==128 and all(i in ids or j in ids for i,j,_ in original)
keep=sorted(set(range(1220))-set(ids))
choices={j:[] for j in ids}
review=[]
open_keys=[]
for k,cfg in plan.items():
    if not (b/(k+'.npy')).exists():
        open_keys.append(k)
        continue
    vec=np.load(b/(k+'.npy'))
    meta=rows(b/'measured'/(k+'.jsonl'))
    expression=read(b/(k+'.expressions.json'))
    cosine=vec@before[keep].T
    for idx,j in enumerate(cfg['ids']):
        rec=meta[idx]
        assert rec['num']==j
        reason=[]
        if any(rec['pose']):
            x,y,roll=map(float,mean(rec['pose'])[:3])
            if y<=-10:reason.append('lowered')
        else:
            x=y=roll=0
            reason.append('no landmarks')
        cue=expression[str(j)]
        if not cue or cue[0]>.12 or cue[1]>.62:reason.append('expression')
        if k=='w01' and j in (78,99,75,80,123):reason.append('art review')
        if k=='y01' and j in (548,543):reason.append('art review')
        # Similar small silhouettes in the first studies of Song Xian and Zhong Yao.
        if (k,j) in {('g01',290),('g05',1004)}:reason.append('art review')
        sim=float(cosine[idx].max())
        if sim>=.90:reason.append('similar')
        entry=dict(num=j,name=labels[j],key=k,x=round(x,5),y=round(y,5),cue=cue,
                   nearest=keep[int(np.argmax(cosine[idx]))],similarity=round(sim,6),reject=reason)
        review.append(entry)
        if reason:continue
        cost=sim+.002*abs(y-3)+.0006*abs(roll)+.003*max(0,abs(x)-34)
        if cue:cost+=.025*cue[1]+.015*cue[0]
        choices[j].append((cost,k,x,y,vec[idx],rec))
drafts=choices.copy()
left=set(ids)
picked={}
# Place the least flexible candidates first. A replacement can never use another ID.
while left:
    j=min(left,key=lambda n:(len(choices[n]),n))
    left.remove(j)
    if not choices[j]:continue
    choice=min(choices[j],key=lambda v:(v[0],v[1]))
    picked[j]=choice
    for i in left:
        choices[i]=[v for v in choices[i] if float(choice[4]@v[4])<.9]
missing=sorted(set(ids)-picked.keys())
print('pending sheets',open_keys,'chosen',len(picked),'unmatched',missing)
if missing:
    for r in review:
        if r['num'] in missing:print(r['num'],r['name'],r['key'],r['y'],r['cue'],r['nearest'],r['similarity'],r['reject'])
if open_keys or missing:sys.exit(1)
selection=[{**{f:r[f] for f in ('num','flip','zone','x','y')},'key':'old'} for r in prior]
for j,(_,k,x,y,v,rec) in picked.items():
    selection[j]=dict(num=j,key=k,flip=False,zone=bucket(x,y),x=round(x,5),y=round(y,5))
# Minimize reflections while keeping the visible left and right counts balanced.
for a,c in [(0,2),(3,5)]:
    counts=Counter(r['zone'] for r in selection[:1220])
    src,dst=(a,c) if counts[a]>counts[c] else (c,a)
    movable=[j for j in ids if selection[j]['zone']==src and j!=32]
    movable.sort(key=lambda j:(prior[j]['zone']!=dst,not prior[j]['flip'],j))
    for j in movable[:(counts[src]-counts[dst])//2]:
        r=selection[j]
        r.update(x=-r['x'],flip=True,zone=dst)
    assert abs(sum(r['zone']==a for r in selection[:1220])-sum(r['zone']==c for r in selection[:1220]))<=1
v=before.copy()
for j,p in picked.items():v[j]=p[4]
assert not pairs(v)
print('selected',Counter(r['key'] for r in selection),'directions',Counter(r['zone'] for r in selection[:1220]))
for r in review:
    j=r['num']
    if not r['reject'] and selection[j]['key']!=r['key']:
        vec=next(x[4] for x in drafts[j] if x[1]==r['key'])
        scores=v[:1220]@vec
        scores[j]=-1
        nearest=int(np.argmax(scores))
        if scores[nearest]>=.9:
            r.update(nearest=nearest,similarity=round(float(scores[nearest]),6))
            r['reject'].append('similar to selected')
        else:
            r['reject'].append('alternate')
(d/'review.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in review))
(b/'chosen.json').write_text(json.dumps(selection,indent=1)+'\n')
np.save(b/'chosen.npy',v)
