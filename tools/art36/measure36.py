"""Use the same two-pass pose estimator and SFace model as production clerk QA."""

import sys, cv2, numpy as np
from collections import Counter
from plan import b, read, save, zone
from hashlib import sha256

sys.path.insert(0, 'tools/turn25')
import alignment, scan


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def run():
    (b / 'vectors').mkdir(exist_ok=True)
    (b / 'pose').mkdir(exist_ok=True)
    trials = {}
    for file in sorted((b / 'logs').glob('*.json')):
        src = read(file)
        assert src['sha'] == sha(b / 'raw' / (file.stem + '.png'))
        if src.get('error'):
            print('layout error', file)
            continue
        for key, t in src['cells'].items():
            trials[key] = t
            if t.get('reject'):
                continue
            path = b / 'candidates' / f'{key}.webp'
            h = sha(path)
            assert h == t['sha']
            v = b / 'vectors' / f'{h}.npy'
            u = b / 'pose' / f'{h}.json'
            if not (u.exists() and v.exists()):
                if scan.score(path)[0] is None:
                    t['reject'] = 'missing'
                    continue
                pose = scan.known[h]
                save(u, pose)
                np.save(v, alignment.feature(path, dict(sha=h, pose=pose)))
            pose = read(u)
            p = alignment.aligned(pose)
            x, y = map(float, p[:2])
            issues = []
            if abs(x) > 25 or not -10 < y <= 16 or (abs(x) < 10 and y > 0):
                issues.append('angle')
            if not 0.48 <= p[10] <= 0.80:
                issues.append('chin')
            a = cv2.imread(str(path))
            assert a.shape == (274, 274, 3)
            gray = cv2.imread(str(path), 0)
            gap = int(np.argmax((gray[:, 42:-42] < 165).sum(axis=1) >= 4))
            if not 14 <= gap <= 27:
                issues.append('gap')
            if any((edge.max(axis=1) < 142).sum() > 100 for edge in [a[0], a[:, 0], a[:, -1]]):
                issues.append('edge')
            if not all(pose):
                issues.append('partial')
            if issues:
                t['reject'] = '+'.join(issues)
            t.update(
                x=x,
                y=y,
                z=zone(x, y),
                gap=gap,
                eyes=round(float(p[6] * 274), 2),
                chin=round(float(p[10] * 274), 2),
            )
    save(b / 'trials.json', trials)
    print(len(trials), Counter(t.get('reject', 'ok') for t in trials.values()))
    for sex in range(2):
        print(
            'sex',
            sex,
            Counter(
                t['z'] for t in trials.values() if (t['n'] + 1) % 2 == sex and not t.get('reject')
            ),
        )


if __name__ == '__main__':
    try:
        run()
    finally:
        scan.model.detector.close()
