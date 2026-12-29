"""Measure rendered pixels, independently of painted-rim annotations."""
from pathlib import Path
import json
import os
import sys

sys.path.insert(0, 'tools/turn25')
import scan
import alignment

root = Path(os.getenv('ART52_OUT', 'build/art31/local/covers40/oil52'))
edition = json.loads((root / 'edition.json').read_text())
scan.known.clear()


def measure(file, mirror):
    _, _, sha = scan.score(file, mirror)
    pose = scan.known[sha]
    avg = alignment.aligned(pose)
    yaw = float(avg[0]) * (-1 if mirror else 1)
    pitch = float(avg[1])
    vec = alignment.feature(file, dict(sha=sha, pose=pose))
    return yaw, pitch, vec


report = {}
try:
    for o in edition['items']:
        if o.get('cover'):
            continue
        i = o['id']
        previous = measure(root / 'before' / (i + '.webp'), o['mirror'])
        x, y, v = measure(root / 'after' / (i + '.webp'), o['mirror'])
        row = dict(yaw=round(x, 3), pitch=round(y, 3), similarity=round(float(v @ previous[2]), 4),
                   pose_ok=abs(x) <= 25 and -10 < y <= 16 and (abs(x) >= 10 or y <= 0))
        report[i] = row
        print(i, *row.values())
finally:
    scan.model.detector.close()
assert len(report) == 19
(root / 'poses.json').write_text(json.dumps(report, indent=2)+'\n')
