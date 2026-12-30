"""Check the installed keys, weights, visible landmarks and similarity results."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import cv2
import numpy as np
from pools import base, build
from remake.local_portrait_data import WEIGHTS


def read(name):
    return json.loads((base/(name+'.json')).read_text())


def describe(values):
    return dict(count=len(values), low=min(values), median=round(median(values),3), high=max(values))


def angles(rows):
    return dict(left=describe([-x for _,x,y in rows if x<=-10]),
                right=describe([x for _,x,y in rows if x>=10]),
                front=sum(abs(x)<10 for _,x,y in rows),
                raised=describe([y for _,x,y in rows if y>=10]))


officers = read('officers')
active = read('selected')
initial = {**read('local'),**read('tiles')}
views = json.loads((build/'angles.json').read_text())
vectors = dict(np.load(build/'vectors.npz'))
hist = Counter(r[0] for r in officers.values())
assert len(WEIGHTS)==61 and len(active)==len({r[4] for r in active.values()})==732
assert len(officers)==1245 and set(hist)==set(range(6))
basis = [[0]*6 for _ in range(2)]
eyes, chins, keys = [], [], []
for group, pools in WEIGHTS.items():
    for gender, slots in enumerate(pools):
        assert len(slots)==6 and sum(w for _,w in slots)==10000
        for slot, w in slots:
            key = f'local-{group}-{slot}'
            src,z,x,y,h,mass = active[key]
            path = Path('game/assets/frontier')/(key+'.webp')
            assert sha256(path.read_bytes()).hexdigest()==h
            assert cv2.imread(str(path)).shape[:2]==(224,224)
            assert initial[src]==[z,x,y,h] and w==mass
            assert z in range(6) and -10<y<=16 and abs(x)<=36
            assert np.isfinite(vectors[h]).all() and np.linalg.norm(vectors[h])>.999
            keys.append(key)
            basis[gender][z]+=w
            coords = np.mean([v for v in views[h] if v],axis=0)
            # A square cropped to a 4:5 thumbnail loses one tenth of each side.
            for pos in (7,9,11,13,15,17,19):
                assert .1<coords[pos]<.9 and 0<coords[pos+1]<1, key
            eyes.extend(coords[[11,13]])
            chins.append(coords[10])
assert set(keys)==set(active)
errors = [max(abs(row[i]/(10000*len(WEIGHTS))-hist[i]/len(officers))*100
              for i in range(6)) for row in basis]
assert max(errors)<1
features = np.stack([vectors[active[k][4]] for k in keys])
scores = np.triu(features@features.T,1)
groups = np.array([k.split('-')[1] for k in keys])
same = np.triu(groups[:,None]==groups,1)
near = sorted([[keys[i],keys[j],round(float(scores[i,j]),6)]
               for i,j in zip(*np.where(scores>=.85))],key=lambda p:-p[2])
assert not np.any(scores[same]>=.85)
skipped = defaultdict(list)
used = {r[0] for r in active.values()}
for k,(z,x,y,h) in initial.items():
    if k in used:
        continue
    reason = ('retired_shared' if k.startswith('local-zhouhu-') else
              'undetected' if z<0 else 'looking_down' if z>=6 else
              'raised_too_far' if y>16 else 'turned_too_far' if abs(x)>36 else 'reserve')
    skipped[reason].append(k)
assert len(used)==732 and len(initial)==933
(base/'unused.json').write_text(json.dumps(skipped,indent=2)+'\n')
(base/'near.json').write_text(json.dumps(near,indent=2)+'\n')
report = dict(active=len(active),new=sum(k.startswith('p') for k in used),
              unused={k:len(v) for k,v in skipped.items()},
              clerk_angles=angles([v[1:4] for v in active.values()]),
              officer_angles=angles([v[:3] for v in officers.values()]),
              officers=[hist[i] for i in range(6)], basis=basis,
              max_error_pp=[round(e,6) for e in errors],
              eye_range=[round(float(v),5) for v in (min(eyes),max(eyes))],
              chin_max=round(float(max(chins)),5), in_group_pairs=int(same.sum()),
              peak_in_group=round(float(scores[same].max()),6),
              across_group_review=len(near), peak_across_groups=near[0][2] if near else None)
print(json.dumps(report,indent=2))
