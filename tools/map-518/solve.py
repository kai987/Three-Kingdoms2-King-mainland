"""Assign only the subject's own measured, eye-level paintings to the new slots."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import numpy as np
from scipy.optimize import linear_sum_assignment

b = Path('build/m518')
d = Path('docs/verification/map-518')
old = d.parent/'map-517'
prior = list(map(json.loads, (old/'selection.jsonl').read_text().splitlines()))
roles = json.loads((old/'roles.json').read_text())
sheets = json.loads((d/'sheets.json').read_text())
targets = sorted({j for row in sheets.values() for j in row['ids']})
assert set(targets) == {r['num'] for r in prior if r['zone'] >= 6} | {5}
# Visual review. Keep Zhuge Liang's full fan, Cai Yan as a woman scholar,
# and the younger likeness of Cao Chong. Each still has to pass the pose check.
preferred = {4: 'a08', 1082: 'a08', 1084: 'a09'}
fixed = Counter(r['zone'] for r in prior[:1220] if r['num'] not in targets)
slots = [i for i,n in enumerate([146,49,146,281,317,281]) for _ in range(n-fixed[i])]
assert len(slots) == len(targets)
options = defaultdict(dict)
for k in sheets:
    file = b/'measured'/(k+'.jsonl')
    bad = []
    for rec in map(json.loads, file.read_text().splitlines()):
        j = rec['num']
        pose = [p for p in rec['pose'] if p]
        if not pose:
            bad.append((j,'miss'))
            continue
        x,y,roll = map(float, np.mean(pose,axis=0)[:3])
        if abs(y) >= 10 or preferred.get(j,k) != k:
            bad.append((j,round(y,1)))
            continue
        role = roles[j]
        # Scholars favour a direct portrait. Warriors favour a three-quarter one.
        front = role['kind']=='front' or role['i'] - role['w'] >= 40
        penalty = abs(y-1)*.46 + abs(roll)*.12 + max(0,abs(x)-30)*.6
        penalty += (front != (abs(x)<10)) * 2 + (2-len(pose))*8
        for flip in (False,True):
            yaw = -x if flip else x
            zone = 4+(yaw>=10)-(yaw<=-10)
            cost = penalty + flip*1.8
            available = options[j]
            if zone not in available or cost < available[zone][0]:
                available[zone] = (cost,dict(num=j,key=k,flip=flip,zone=zone,
                                             x=round(yaw,5),y=round(y,5)))
    print(k,'outside level / excluded',bad)
print('slots',Counter(slots),'options',Counter(tuple(sorted(options[j])) for j in targets))
cost = np.array([[options[j].get(z,(1e6,))[0] for z in slots] for j in targets])
chosen = [{key:r[key] for key in ('num','flip','zone','x','y')} | {'key':'old'} for r in prior]
missing = []
for i,t in zip(*linear_sum_assignment(cost)):
    j,z = targets[i],slots[t]
    if cost[i,t] >= 1e6:
        missing.append((j,prior[j]['name'],z))
    else:
        chosen[j] = options[j][z][1]
if missing:
    print('unfilled',missing)
    raise SystemExit(1)
assert all(r['zone'] < 6 for r in chosen)
print('new frames',Counter(chosen[j]['key'] for j in targets))
(b/'chosen.json').write_text(json.dumps(chosen,indent=1)+'\n')
