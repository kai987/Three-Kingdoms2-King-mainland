"""Decide between multiple measured redraws while preserving faces within their own slots."""
from collections import Counter
import json
from pathlib import Path
import numpy as np
from alignment import feature,aligned,frame,measure
from check import before,b,d,alternatives,valid

poses=json.loads((b/'angles.json').read_text())
save=b/'aligned.npz'
cache=dict(np.load(save)) if save.exists() else {}
def vec(file,h):
    if h not in cache:
        cache[h]=feature(Path(file),dict(sha=h,pose=poses[h]))
    return cache[h]

def issues(file,row):
    k,x,y,h,_=row
    if not valid(x,y):return 'angle'
    if k[0] in 'mr':return 'curtain'
    p=aligned(poses[h])
    if before[file][0] in ('kin','local','court/people'):
        if any(not (.10<p[i]<.90 and 0<p[i+1]<1) for i in (7,9,11,13,15,17,19)):
            return 'edge'
    else:
        offset,margin=measure(p,frame(p))
        if offset>.05 or margin<0:return 'frame'
    return ''

plans=alternatives()
candidates={file:[r for r in rows if not issues(file,r)] for file,rows in plans.items()}
unmatched=[p for p,rows in candidates.items() if not rows]
print('unmatched',unmatched,flush=True)
choices={file:rows[-1] for file,rows in candidates.items() if rows}
# The art direction favours original expression, but repeated frontal poses
# of different named characters should not crowd a roster.
files=[p for p,r in before.items() if r[0]=='officer' or '/later/' in p or '/imperial/' in p]
ids=np.array([Path(file).stem for file in files])
def current(file):
    if file in choices:
        k,x,y,h,_=choices[file]
        return vec(b/'tiles'/(k+'.webp'),h)
    return vec(b/'input'/file,before[file][3])
V=np.stack([current(file) for file in files])
for sweep in range(3):
    conflict=(V@V.T>=.85)&(ids[:,None]!=ids[None,:])
    for i in np.argsort(-conflict.sum(1),kind='stable'):
        file=files[i]
        if len(candidates.get(file,[]))<2:continue
        first=vec(b/'input'/file,before[file][3])
        def cost(r):
            v=vec(b/'tiles'/(r[0]+'.webp'),r[3])
            sims=(V@v)[ids!=ids[i]]
            return (int((sims>=.85).sum()),round(float(sims.max()),5)-.18*round(float(v@first),5))
        choices[file]=min(candidates[file],key=cost)
        V[i]=current(file)
np.savez(save,**cache)
print('options',Counter(map(len,candidates.values())))
assert not unmatched and len(choices)==804
(d/'choice.json').write_text(json.dumps({p:r[0] for p,r in choices.items()},indent=1)+'\n')
report={k:[name,x,y,h,crop,issues(name,row) or 'alternate']
        for name,rows in plans.items() for row in rows for k,x,y,h,crop in [row] if k!=choices[name][0]}
print('unused',Counter(row[-1] for row in report.values()))
(d/'unused.json').write_text(json.dumps(report,indent=1)+'\n')
