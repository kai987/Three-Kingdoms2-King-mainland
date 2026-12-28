"""Re-measure all old mixed-family portraits from the pinned commit."""

from plan import b, save
from publish import original, digest
import numpy as np
import sys

sys.path.insert(0, 'tools/turn25')
import alignment, scan


def run():
    before = original()
    root = b / 'before'
    root.mkdir(exist_ok=True, parents=True)
    vectors = []
    for n in range(33, 361):
        path = root / f'kin-{n}.webp'
        path.write_bytes(before[n])
        h = digest(before[n])
        scan.score(path)
        pose = scan.known[h]
        assert any(pose), n
        vectors.append(alignment.feature(path, dict(sha=h, pose=pose)))
    table = np.stack(vectors)
    scores = np.triu(table @ table.T, 1)
    results = dict(
        images=len(table),
        compared=328 * 327 // 2,
        highest=float(scores.max()),
        above_080=int((scores >= 0.8).sum()),
        above_085=int((scores >= 0.85).sum()),
        pairs=[
            [33 + int(i), 33 + int(j), float(scores[i, j])]
            for i, j in zip(*np.where(scores >= 0.85))
        ],
    )
    save(b / 'baseline.json', results)
    print({k: v for k, v in results.items() if k != 'pairs'})


if __name__ == '__main__':
    try:
        run()
    finally:
        scan.model.detector.close()
