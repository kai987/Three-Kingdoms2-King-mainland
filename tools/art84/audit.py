"""Measure the actual installed paintings against all other officer identities."""
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, 'tools/turn25')
import alignment
import scan

out = Path('docs/verification/art84')
game = Path('game/assets')
targets = sorted((game / 'officers').glob('historical-lady-*.webp'))
new = [p for p in targets if (out / 'raw' / (p.stem.split('-')[-1] + '.png')).exists()]
assert len(new) == 6
keys = ['officers', 'court/rulers', 'frontier']
pool = sorted(p for folder in keys for p in (game / folder).rglob('*.webp')
              if not p.stem.startswith(('local-', 'kin-', 'clerk-')) and 'bust' not in p.parts)
rows, skipped, vectors, inventory = {}, [], {}, {}
try:
    for path in new + [p for p in pool if p not in new]:
        yaw, pitch, digest = scan.score(path)
        views = scan.known[digest]
        inventory[str(path)] = digest
        if path in new:
            raw = out / 'raw' / (path.stem.split('-')[-1] + '.png')
            assert cv2.imread(str(raw)).shape == (1536, 1024, 3)
            assert cv2.imread(str(path)).shape == (1024, 1024, 3)
            valid = (yaw is not None and abs(yaw) <= 25 and -10 < pitch <= 16
                     and (abs(yaw) >= 10 or pitch <= 0))
            rows[path.stem] = dict(sha256=digest, yaw=yaw, pitch=pitch, views=views, accepted=valid,
                                   original=hashlib.sha256(raw.read_bytes()).hexdigest())
            print(path.stem, yaw, pitch, valid, flush=True)
        if yaw is None:
            skipped.append(str(path))
            continue
        vectors[path] = alignment.feature(path, dict(sha=digest, pose=views))
finally:
    scan.model.detector.close()
for path in new:
    if path not in vectors:
        continue
    ranked = sorted(((float(v @ vectors[path]), str(p)) for p, v in vectors.items() if p != path), reverse=True)
    rows[path.stem].update(nearest=ranked[:3], review=[r for r in ranked if r[0] >= .85])
    print(path.stem, ranked[0], flush=True)
(out / 'angles.json').write_text(json.dumps(rows, indent=2) + '\n')
(out / 'gallery.json').write_text(json.dumps(dict(missing=skipped, inventory=inventory), indent=1) + '\n')
print('compared', len(vectors), 'unmatched', skipped)
assert all(r['accepted'] for r in rows.values())
