"""Check art36 candidates against all the active clerk portraits used as pose guides."""

from pathlib import Path
import sys

import numpy as np

from plan import b, d, read, save
from publish import digest

sys.path.insert(0, 'tools/turn25')
import alignment, scan


def run():
    registry = read(d.parent / 'art31' / 'portraits.json')
    faces = {}
    for h, row in registry.items():
        file = row[0]
        if not file.startswith(('frontier/bust/local-', 'court/people/bust/clerk-')):
            continue
        path = Path('game/assets') / file
        assert digest(path.read_bytes()) == h
        cache = b / 'vectors' / (h + '.npy')
        if not cache.exists():
            scan.score(path)
            np.save(cache, alignment.feature(path, dict(sha=h, pose=scan.known[h])))
        faces[path.stem] = np.load(cache)
    assert len(faces) == 1240
    trials = read(b / 'trials.json')
    keys = [k for k, t in trials.items() if not t.get('reject')]
    vectors = np.stack([np.load(b / 'vectors' / (trials[k]['sha'] + '.npy')) for k in keys])
    scores = vectors @ np.stack(list(faces.values())).T
    labels = list(faces)
    result = {k: [labels[int(np.argmax(row))], float(np.max(row))] for k, row in zip(keys, scores)}
    save(b / 'clerks.json', result)
    print(
        len(faces),
        'clerks',
        len(result),
        'candidate matches',
        sum(v[1] >= 0.85 for v in result.values()),
    )


if __name__ == '__main__':
    try:
        run()
    finally:
        scan.model.detector.close()
