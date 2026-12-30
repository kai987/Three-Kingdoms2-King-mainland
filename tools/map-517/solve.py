"""Assign existing artwork and repaints by measured pose and character role."""
import hashlib, json
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.optimize import linear_sum_assignment
b=Path('build/m517')
d=Path('docs/verification/map-517')
def lines(f):
    return [json.loads(s) for s in f.read_text().splitlines()]
base=lines(d/'baseline.jsonl')
roles=json.load((d/'roles.json').open())
target=[146,49,146,244,268,244,49,25,49]
size=sum(target)
def angles(r):
    return np.mean([v for v in r['pose'] if v],axis=0).tolist()
def zone(x,y):
    return 4+(x>=10)-(x<=-10)+3*((y<=-10)-(y>=10))
def direction(z):
    return 'low' if z>=6 else 'up' if z<3 else 'front' if z==4 else 'level'
costs=np.full((size,9),1e6)
choices=[{} for r in base]
def offer(r,key):
    j=r['num']
    if not any(r['pose']):return
    profile=roles[j]
    name=profile['name']
    x,y,roll,mx,my=angles(r)[:5]
    kind=profile['kind']
    for flip in [False,True]:
        if flip and name=='夏侯惇':continue
        u=-x if flip else x
        z=zone(u,y)
        view=direction(z)
        preference={
           'low':{'low':0,'front':14,'level':17,'up':30},
           'level':{'low':14,'front':9,'level':0,'up':14},
           'up':{'low':32,'front':18,'level':10,'up':0},
           'front':{'low':19,'front':0,'level':10,'up':17}
        }[kind][view]
        opt=dict(num=j,key=key,flip=flip,zone=z,x=round(u,5),y=round(y,5))
        if j>=size:
            choices[j][int(flip)]=opt
            continue
        penalty=preference*(3 if j<64 or base[j]['group']=='court' else 1)
        penalty+=max(0,abs(roll)-10)*.8
        penalty+=max(0,abs(u)-35)*.45+max(0,abs(y)-25)*.45
        penalty+=max(0,2-abs(abs(y)-10))+max(0,2-abs(abs(x)-10))
        penalty+=4*(key!='old')+1.2*flip+3*(not all(r['pose']))
        if view=='up':penalty+=(profile['i']-profile['w'])*.042
        if view=='low':penalty+=(profile['w']-profile['i'])*.08
        if z==4:penalty-=profile['a']*.032
        salt=int(hashlib.sha256(f"{profile['id']}:{key}:{z}".encode()).hexdigest()[:8],16)
        penalty+=salt/2**32
        if penalty<costs[j,z]:
            costs[j,z]=penalty
            choices[j][z]=opt
for row in lines(b/'before.jsonl'):offer(row,'old')
for sheet in sorted(json.loads((d/'sheets.json').read_text())):
    path=b/'measured'/(sheet+'.jsonl')
    for r in lines(path):offer(r,path.stem)
slots=np.repeat(range(9),target)
rows,cols=linear_sum_assignment(costs[:,slots])
picked=[choices[j].get(z,dict(num=int(j),key='none',zone=int(z))) for j,z in zip(rows,slots[cols])]
print('Feasible',np.sum(costs<1e6,axis=0),'Target',target)
print('Missing',Counter(p['zone'] for p in picked if p['key']=='none'))
print('Sources',Counter(p['key'] for p in picked))
print('Matching',Counter((roles[p['num']]['kind'],direction(p['zone'])) for p in picked))
print('Lock',[(roles[i]['name'],p['zone'],p['key']) for i,p in enumerate(picked[:16])])
assert all(p['key']!='none' for p in picked), 'More candidate portraits required'
for j in range(size,len(base)):
    picked.append(choices[j][int(roles[j]['name'] in ['曹操','刘备'])])
(b/'chosen.json').write_text(json.dumps(picked,ensure_ascii=False,indent=1)+'\n')
