"""Measure the released WebPs. No edits, geometry corrections or normalization of poses."""
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import cv2
import numpy as np

work = Path('build/art35')
docs = Path('docs/verification/art35')


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def zone(x, y):
    return 4 + int(x >= 10) - int(x <= -10) - 3 * int(y >= 10)


def groups():
    for line in (docs/'groups.txt').read_text().splitlines():
        region, *numbers = line.split()
        yield [f'local-{region}-{n}' for n in numbers]


def measure(path):
    import alignment
    import scan
    digest = sha(path)
    cache = work/'stats'/(digest+'.json')
    feature = work/'features'/(digest+'.npy')
    if not cache.exists() or not feature.exists():
        if scan.score(path)[0] is None:
            return None
        pose = scan.known[digest]
        vec = alignment.feature(path, dict(sha=digest, pose=pose))
        np.save(feature, vec)
        cache.write_text(json.dumps(pose))
    return alignment.aligned(read(cache)), np.load(feature)


def assess(cell, who, rows, old):
    new = work/'candidates'/(cell+'.webp')
    issues = []
    trial = dict(person=who, sha=sha(new), issues=issues)
    data = measure(new)
    if data is None:
        issues.append('missing')
        return trial
    pose, vector = data
    x, y = pose[:2]
    if abs(x)>25 or not -10<y<=16 or (abs(x)<10 and y>0):
        issues.append('angle')
    if zone(x,y) != zone(rows[who]['x'], rows[who]['y']):
        issues.append('zone')
    if not .48<=pose[10]<=.80:
        issues.append('chin')
    img = cv2.imread(str(new))
    assert img.shape == (274,274,3)
    pixels = cv2.imread(str(new),0)
    gap = int(np.argmax((pixels[:,42:-42] < 165).sum(axis=1) >= 4))
    if not 14<=gap<=27:
        issues.append('gap')
    if any((edge.max(axis=1)<142).sum()>100 for edge in [img[0], img[:,0], img[:,-1]]):
        issues.append('edge')
    trial.update(x=round(float(x),6), y=round(float(y),6), gap=gap,
                 eyes=round(float(pose[6]*274),2), chin=round(float(pose[10]*274),2),
                 match=round(float(vector @ old[who]),6))
    return trial


def audit():
    rows = read(work/'rows.json')
    pools = defaultdict(list)
    old = {}
    for who, row in rows.items():
        f = work/'before'/(who+'.webp')
        assert sha(f) == row['h']
        pose, old[who] = measure(f)
        assert zone(*pose[:2]) == zone(row['x'], row['y'])
        pools[who.split('-')[1] if who.startswith('local-') else 'home'].append(who)
    assert len(pools)==62 and all(len(v)==20 for v in pools.values())
    trials, best = {}, {}
    for p, ids in read(work/'pages.json').items():
        if not (work/'raw'/f'{p}.png').exists():
            continue
        for i, who in enumerate(ids,1):
            cell = f'{p}-{i:02}'
            t = trials[cell] = assess(cell, who, rows, old)
            if not t['issues']:
                best.setdefault(who,cell)
    if (docs/'reviewed.json').exists():
        for person, cell in read(docs/'reviewed.json').items():
            assert trials[cell]['person']==person and not trials[cell]['issues']
            best[person]=cell
    current = old.copy()
    for who, cell in best.items():
        current[who] = np.load(work/'features'/(trials[cell]['sha']+'.npy'))
    pairs = [(a,b,round(float(old[a]@old[b]),6),round(float(current[a]@current[b]),6))
             for ids in pools.values() for a,b in combinations(ids,2)]
    targets = {p for g in groups() for p in g[1:]}
    print('accepted', len(best), 'of',len(targets))
    for cell,t in trials.items():
        if t['person'] not in best:
            print(cell,t['person'],*t['issues'],t.get('x'),t.get('y'),t.get('gap'))
    print('high pairs including selected candidates')
    for a,b,f,s in sorted(pairs,key=lambda p:-p[3]):
        if s>=.78 and (a in best or b in best):
            print(a,b,f,s)
    print('above 0.80', sum(p[2]>=.80 for p in pairs),sum(p[3]>=.80 for p in pairs))
    (work/'measurements.json').write_text(json.dumps(dict(trials=trials,best=best,pairs=pairs)))


if __name__=='__main__':
    sys.path.insert(0,'tools/turn25')
    import scan
    for sub in ['features','stats']:
        (work/sub).mkdir(exist_ok=True)
    try:
        audit()
    finally:
        scan.model.detector.close()
