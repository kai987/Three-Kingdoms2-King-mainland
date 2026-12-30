"""Measure actual encodings, including the rejected alternatives. No game writes."""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, 'tools/turn25')
import alignment
import scan

work = Path('build/art32')
boxes = json.loads((work / 'boxes.json').read_text())
base = json.loads((work / 'base.json').read_text())
paths = {key: work / 'pack' / (key + '.webp') for key in boxes}
for sha, (path, *_) in base.items():
    if path.startswith('court/people/bust/clerk-'):
        paths['before-' + Path(path).stem] = work / 'baseline' / Path(path).name
poses, vectors, views = {}, {}, {}
for i, (key, path) in enumerate(paths.items()):
    x, y, h = scan.score(path)
    poses[key] = [x, y, h]
    if x is not None:
        views[key] = scan.known[h]
        vectors[key] = alignment.feature(path, dict(sha=h, pose=scan.known[h]))
    if i % 250 == 0:
        print(i, 'of', len(paths), flush=True)
(work / 'views.json').write_text(json.dumps(views))
(work / 'poses.json').write_text(json.dumps(poses))
np.savez(work / 'vectors.npz', **vectors)
print('measured', len(vectors), 'undetected', sorted(poses.keys() - vectors.keys()))
