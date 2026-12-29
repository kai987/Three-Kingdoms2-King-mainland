"""Measure the actual displayed WebPs in both orientations and compare identities."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, 'tools/turn25')
import alignment
import scan

D = Path('docs/verification/art46')
B = Path('build/art46')
cache = Path('build/art37/vectors')
rows = json.loads((D.parent/'art37/base.json').read_text())
installed = json.loads((D/'installed.json').read_text())
scan.known.clear()
poses = {}
vectors = []
chosen = {v['id'] for v in installed.values()}
for i in range(len(rows)):
    row = rows[str(i)]
    file = Path('game') / row['path']
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    cached = cache / (digest+'.npy')
    if '--cache' in sys.argv and i not in chosen and cached.exists():
        vectors.append(np.load(cached))
        continue
    x, y, h = scan.score(file, row['mirror'])
    assert h == digest and x is not None, file
    pose = scan.known[h]
    vectors.append(alignment.feature(file, dict(sha=h, pose=pose)))
    if i in chosen:
        art = installed['/'+row['path']]
        assert h == art['sha'] and art['id'] == i
        avg = alignment.aligned(pose)
        x = float(avg[0]) * (-1 if row['mirror'] else 1)
        y = float(avg[1])
        assert abs(x) <= 25 and -10 < y <= 16 and (abs(x) >= 10 or y <= 0), (file,x,y)
        poses[str(i)] = dict(sha=h, yaw=x, pitch=y, passes=sum(bool(v) for v in pose),
                             eye=round(float(avg[6]),5), chin=round(float(avg[10]),5))
        print(i, round(x,3), round(y,3), art['topOfHat'])
assert len(poses) == len(installed) == 183
matrix = np.stack(vectors)
same, review, closest = [], [], []
checked = 0
for i in sorted(chosen):
    similarities = matrix @ matrix[i]
    different = []
    for j, score in enumerate(similarities):
        if j == i:
            continue
        pair = [i, j, round(float(score),5)]
        if rows[str(i)]['key'] == rows[str(j)]['key']:
            if i < j:
                same.append(pair)
            continue
        different.append(pair)
        if j in chosen and j < i:
            continue
        checked += 1
        if score >= .85:
            review.append(pair)
    closest.append(max(different, key=lambda p:p[2]))
assert checked + len(same) == len(chosen)*(2*len(rows)-len(chosen)-1)//2
print('within ruler',same,'cross-ruler maximum',max(closest,key=lambda p:p[2]),'review',review)
report = dict(portraits=poses, same=same, checked=checked, closest=closest, review=review)
f = D/'audit.json'
if '--write' in sys.argv:
    f.write_text(json.dumps(report, indent=2)+'\n')
else:
    assert json.loads(f.read_text()) == report
scan.model.detector.close()
