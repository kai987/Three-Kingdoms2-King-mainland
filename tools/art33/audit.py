"""Read-only pixel checks on original and redrawn portraits. No rotation or recropping."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import statistics
import sys

import cv2
import numpy as np

sys.path.insert(0, 'tools/turn25')
import alignment
import scan

work = Path('build/art33')
docs = Path('docs/verification/art33')
roster = json.loads((docs.parent / 'art31/portraits.json').read_text())
cases = json.loads((docs / 'prompts.json').read_text())


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def pose(file):
    x, y, h = scan.score(file)
    if x is None:
        raise ValueError(f'Cannot measure {file}')
    assert all(scan.known[h]), f'Missing orientation for {file}'
    values = alignment.aligned(scan.known[h])
    return np.array([x, y, values[2], *values[5:7], *values[9:11]])


def direction(x, y, *_):
    return (int(x >= 10) - int(x <= -10), y >= 10)


def margin(img, who):
    assert img.shape == (274, 274)
    # Light ground as in art32. For the dark-ground hair bun in clerk-12
    # evaluate the reflected light on the upper hair, away from its hairpin.
    if who == 'clerk-12':
        mask = img[:, 85:-108] > 62
    else:
        assert who.startswith('local-')
        mask = img[:, 42:-42] < 165
    indices = np.flatnonzero(mask.sum(axis=1) >= 4)
    assert len(indices)
    return int(indices[0])


def probe(sample, who, old, ref):
    raw = work / 'raw' / (sample + '.png')
    new = work / 'preview' / (sample + '.webp')
    width, height = cv2.imread(str(raw), 0).shape
    assert width == height and width >= 512
    before = pose(old)
    assert np.allclose(before[:2], ref[2:4], atol=1e-5, rtol=0)
    now, master = pose(new), pose(raw)
    old_top = margin(cv2.imread(str(old), 0), who)
    new_top = margin(cv2.imread(str(new), 0), who)
    problems = []
    for item, data in [('webp', now), ('png', master)]:
        x, y = data[:2]
        if abs(x) > 25 or not -10 < y <= 16 or (abs(x) < 10 and
                (y >= 5 if who.startswith('local-') else y > 0)):
            problems.append(item + '-pose')
        if direction(*data) != direction(*before):
            problems.append(item + '-direction')
        if max(abs(data[:3] - before[:3])) > 2:
            problems.append(item + '-rotation')
        if max(abs(data[3:] - before[3:])) > .02:
            problems.append(item + '-landmarks')
    if not new_top or abs(new_top - old_top) > .02 * 274:
        problems.append('headroom')
    img_input = Path(cases[sample]['path'])
    return dict(id=who, crop=ref[8], side=width, original=before.round(6).tolist(),
                master=master.round(6).tolist(), candidate=now.round(6).tolist(),
                top=[old_top, new_top], issues=problems,
                sha256=dict(original=digest(old), reference=digest(img_input),
                            master=digest(raw), candidate=digest(new)))


def run():
    portraits = {}
    for h, row in roster.items():
        if row[0].startswith(('frontier/bust/local-', 'court/people/bust/clerk-')):
            path = Path('game/assets') / row[0]
            assert digest(path) == h and row[9] == 274
            assert path.stem not in portraits
            portraits[path.stem] = (path, row)
    assert len(portraits) == 1240
    crops = {who: r[8] for who, (_, r) in portraits.items() if r[8] < 274}
    counts = Counter(crops.values())
    assert len(crops) == 1139
    assert {file.stem for file in (work/'raw').glob('*.png')} == set(cases)
    trials = {}
    for sample, prompt in cases.items():
        who = Path(prompt['path']).stem
        assert who in crops
        trials[sample] = probe(sample, who, *portraits[who])
    selected = {}
    for sample, row in trials.items():
        if not row['issues']:
            assert row['id'] not in selected
            selected[row['id']] = sample
    unpaired = sorted(set(crops) - selected.keys(), key=lambda k: (crops[k], k))
    report = dict(population=len(portraits), smaller=len(crops), median=statistics.median(crops.values()),
                  histogram=dict(sorted(counts.items())),
                  below={n: sum(x < n for x in crops.values()) for n in (40, 120, 160, 240, 274)},
                  attempted=len(trials), selected=selected, unpaired=len(unpaired), trials=trials)
    (work/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    print('sample, before, after, reasons')
    for tag, t in trials.items():
        print(tag, t['original'][:2], t['candidate'][:2], t['issues'])
    print(len(selected), 'paired,', len(unpaired), 'unpaired')
    (work/'unpaired.csv').write_text('key,crop_px,shipping_sha256\n' + ''.join(
        f'{k},{crops[k]},{digest(portraits[k][0])}\n' for k in unpaired))


if __name__ == '__main__':
    try:
        run()
    finally:
        scan.model.detector.close()
