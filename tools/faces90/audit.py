"""Check shipped WebPs against the immutable roster and compare the entire face pool."""
from collections import Counter
import csv
import json
import math
from pathlib import Path
import sys

from install import BUILD, GAME, OUT, SUBJECTS, digest, export, write

sys.path.insert(0, 'tools/turn25')
import alignment
import scan
import numpy as np


def measure(path, mirror=False):
    yaw, pitch, sha = scan.score(path, mirror=mirror)
    views = scan.known[sha]
    assert all(views), path
    p = alignment.aligned(views)
    sign = -1 if mirror else 1
    chin = math.degrees(math.atan2(sign*(p[5]-p[9]), p[10]-p[6]))
    angles = dict(yaw=yaw, pitch=pitch, roll=round(-sign*float(p[2]), 6),
                  chin=round(chin, 6), sha=sha, passes=len(views))
    return angles, alignment.feature(path, dict(sha=sha, pose=views))


def audit():
    subjects = {r['key']: r for r in SUBJECTS}
    (BUILD / 'options').mkdir(parents=True, exist_ok=True)
    compare, attempts, vectors = {}, {}, {}
    before = {k: measure(BUILD / 'old' / (k+'.webp'), r['mirrored']) for k, r in subjects.items()}
    with (OUT / 'crops.csv').open() as f:
        for r in csv.DictReader(f):
            k = r['key']
            t = subjects[k]
            path = BUILD / 'options' / (r['option'] + '.webp')
            data = export(r, path)
            angles, vector = measure(path, t['mirrored'])
            prior, old_feature = before[k]
            assert prior['sha'] == t['sha']
            angles['likeness'] = round(float(old_feature @ vector), 6)
            angles['gap'] = int(r['hair']) - int(r['y'])
            angles['source'] = digest((OUT/'raw'/(r['sheet']+'.png')).read_bytes())
            attempts[r['option']] = angles
            if r['selected'] != '1':
                continue
            assert k not in compare and Path(t['file']).read_bytes() == data
            assert prior['yaw']*angles['yaw'] > 0
            assert 10 <= abs(angles['yaw']) <= 25 and -5 <= angles['pitch'] <= 8
            assert abs(angles['roll']) <= 5 and abs(angles['chin']) <= 10
            assert abs(angles['chin']) < abs(prior['chin']) and abs(angles['roll']) < abs(prior['roll'])
            compare[k] = dict(before=prior, after=angles, option=r['option'])
            vectors[t['file']] = vector
    assert len(attempts) == 92 and len(vectors) == len(compare) == 20
    write(OUT/'attempts.json', attempts)
    old = OUT.parent/'faces89'
    with (old/'survey.csv').open() as f:
        ref = {row['file']:row['sha256'] for row in csv.DictReader(f)}
    for name, delta in json.loads((old/'changes.json').read_text()).items():
        assert ref['game/'+name] == delta['before']
        ref['game/'+name] = delta['after']
    for t in SUBJECTS:
        assert ref[t['file']] == t['sha']
    for name, sha in ref.items():
        if name in vectors:
            continue
        path = Path(name)
        assert digest(path.read_bytes()) == sha, name
        cache = Path('build/faces88/vec') / (sha+'.npy')
        if '--cached' in sys.argv and cache.exists():
            vectors[name] = np.load(cache)
        else:
            _, _, key = scan.score(path)
            vectors[name] = alignment.feature(path, dict(sha=key, pose=scan.known[key]))
    assert len(vectors) == len(ref) == 3234
    for t in SUBJECTS:
        name = t['file']
        scores = sorted(((round(float(vectors[name] @ f), 6), n)
                         for n, f in vectors.items() if name != n), reverse=True)
        compare[t['key']].update(nearest=scores[:3], review=[s for s in scores if s[0] >= .80])
        print(t['key'], scores[0][0], sum(v >= .85 for v, n in scores))
    write(OUT/'angles.json', compare)
    # All mixed-origin children are counted once per key, independent of in-game draws.
    changes = {t['k']:compare[t['key']] for t in SUBJECTS}
    sets = {}
    for sex, first in [('son', 33), ('daughter', 34)]:
        after, prior = Counter(), Counter()
        for i in range(first,361,2):
            key = f'kin-{i}'
            yaw, pitch, _ = scan.score(GAME/f'assets/frontier/{key}.webp')
            prev = changes[key]['before'] if key in changes else dict(yaw=yaw,pitch=pitch)
            for x,y,c in [(yaw,pitch,after),(prev['yaw'],prev['pitch'],prior)]:
                c[('left' if x <= -10 else 'right' if x >= 10 else 'front') + ('Up' if y >= 10 else '')] += 1
        sets[sex] = dict(before=prior, after=after)
    write(OUT/'directions.json', sets)


if __name__ == '__main__':
    try:
        audit()
    finally:
        scan.model.detector.close()
