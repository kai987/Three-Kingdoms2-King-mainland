"""Compare against the approved slot list, or explicitly install a new selection."""

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile

import cv2
import numpy as np
from plan import b, d, read, slot, zone

BASE = 'a87db6e3cb658f3bbf298c2ed754777f49f8c2d4'
ASSETS = Path('game/assets/frontier')


def original():
    paths = [str(ASSETS / f'kin-{n:02}.webp') for n in range(1, 361)]
    data = subprocess.check_output(['git', 'archive', BASE, '--', *paths])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        return {n: archive.extractfile(p).read() for n, p in enumerate(paths, 1)}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def csv_data(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator='\n').writerows(rows)
    return out.getvalue()


def as_json(data):
    return json.dumps(data, ensure_ascii=False, indent=1) + '\n'


def run(install):
    ids = range(33, 361)
    before = original()
    clerks = read(b / 'clerks.json')
    slots = read(d / 'slots.json')
    pages = {**read(d / 'first.json'), **read(d / 'retakes.json')}
    trials = read(b / 'trials.json')
    drop = read(d / 'review.json') if (d / 'review.json').exists() else {}
    chosen = read(b / 'best.json' if install else d / 'selected.json')
    keys = [chosen[str(n)] for n in ids]
    assert len(set(keys)) == len(chosen) == len(slots) == 328
    assert len(set(t['sha'] for t in (trials[k] for k in keys))) == 328
    assert not {trials[k]['sha'] for k in keys}.intersection(map(digest, before.values()))
    assert set(pages) == {p.stem for p in (b / 'raw').glob('*.png')}
    sheets = [
        ['atlas', 'width', 'height', 'slots', 'used', 'raw_sha256', 'guide_sha256', 'prompt_sha256']
    ]
    records = [
        [
            'cell',
            'portrait',
            'result',
            'left',
            'top',
            'side',
            'yaw',
            'pitch',
            'direction',
            'headroom',
            'eye',
            'chin',
            'sha256',
            'old_sha256',
        ]
    ]
    results = Counter()
    for name, cells in sorted(pages.items()):
        log = read(b / 'logs' / f'{name}.json')
        assert 0 < len(cells) <= 12 and 'error' not in log
        raw = b / 'raw' / f'{name}.png'
        assert digest(raw.read_bytes()) == log['sha']
        sheets.append(
            [
                name,
                log['width'],
                log['height'],
                len(cells),
                sum(k.startswith(name + '-') for k in keys),
                log['sha'],
                digest((b / 'ref' / raw.name).read_bytes()),
                digest((d / 'prompts' / f'{name}.txt').read_bytes()),
            ]
        )
        for i, cell in enumerate(cells):
            n = cell if isinstance(cell, int) else cell['n']
            k = f'{name}-{i+1:02}'
            t = trials[k]
            assert t['n'] == n
            verdict = (
                t.get('reject')
                or drop.get(k)
                or (('like-' + clerks[k][0]) if clerks[k][1] >= 0.85 else None)
                or ('use' if k == chosen[str(n)] else 'alternate')
            )
            if k == chosen[str(n)]:
                assert verdict == 'use'
                if log['width'] == 1491:
                    assert (
                        t['left'] == [83, 433, 784, 1134][i % 4]
                        and 25 <= t['top'] - [0, 350, 701][i // 4] <= 52
                    )
                else:
                    assert t['left'] == 362 * (i % 4) + 44 and 25 <= t['top'] - 362 * (i // 4) <= 61
            results[verdict] += 1
            records.append(
                [
                    k,
                    f'kin-{n}',
                    verdict,
                    t.get('left'),
                    t.get('top'),
                    274 if 'sha' in t else '',
                    *(t.get(a) for a in ['x', 'y', 'z', 'gap', 'eyes', 'chin', 'sha']),
                    digest(before[n]),
                ]
            )
    assert results['use'] == 328 and len(records) == len(trials) + 1
    selected = [trials[k] for k in keys]
    assert max(clerks[k][1] for k in keys) < 0.85
    for n, k, t in zip(ids, keys, selected):
        s = slots[str(n)]
        assert (s['styles'], s['share'], s['arity']) == slot(n)
        assert s['sex'] == (n + 1) % 2 and n == t['n']
        x, y = t['x'], t['y']
        assert abs(x) <= 25 and -10 < y <= 16 and (abs(x) >= 10 or y <= 0)
        assert 14 <= t['gap'] <= 27 and 274 * 0.48 <= t['chin'] <= 274 * 0.80
        assert t['z'] == zone(x, y)
        src = b / 'candidates' / f'{k}.webp'
        assert digest(src.read_bytes()) == t['sha'] and cv2.imread(str(src)).shape == (274, 274, 3)
    zones = ['LU', 'RU', 'L', 'F', 'R']
    benchmark = [68, 75, 272, 549, 281]
    directions = {}
    for i, label in enumerate(['male', 'female']):
        counts = Counter(t['z'] for t in selected[i::2])
        directions[label] = [counts[z] for z in zones]
        assert all(abs(a / 164 - c / 1245) <= 0.01 for a, c in zip(directions[label], benchmark))
    features = np.stack([np.load(b / 'vectors' / f"{t['sha']}.npy") for t in selected])
    similarity = np.triu(features @ features.T, 1)
    pairs = [['first', 'second', 'cosine', 'shared_group']]
    for i, j in zip(*np.where(similarity >= 0.8)):
        same = set(slots[str(ids[i])]['styles']) == set(slots[str(ids[j])]['styles'])
        pairs.append([f'kin-{ids[i]}', f'kin-{ids[j]}', f'{similarity[i,j]:.7f}', int(same)])
        assert similarity[i, j] < (0.82 if same else 0.85)
    stats = dict(
        base=BASE,
        images=328,
        sheets=len(pages),
        cells=len(trials),
        decisions=dict(results),
        by_origins=Counter(s['arity'] for s in slots.values()),
        zones=zones,
        officers=benchmark,
        directions=directions,
        ranges={
            a: [min(t[a] for t in selected), max(t[a] for t in selected)]
            for a in ['x', 'y', 'gap', 'eyes', 'chin']
        },
        compared=328 * 327 // 2,
        highest=float(similarity.max()),
        against_clerks=328 * 1240,
        highest_clerk=max(clerks[k][1] for k in keys),
        pairs_at_080=len(pairs) - 1,
        from_first=sum(k.startswith('k') for k in keys),
    )
    for n in range(1, 33):
        assert (ASSETS / f'kin-{n:02}.webp').read_bytes() == before[n]
    files = {
        'sheets.csv': csv_data(sheets),
        'trials.csv': csv_data(records),
        'pairs.csv': csv_data(pairs),
        'results.json': as_json(stats),
        'selected.json': as_json(chosen),
    }
    for dest, data in files.items():
        if install:
            (d / dest).write_text(data)
        assert (d / dest).read_text() == data, dest
    for n, k in zip(ids, keys):
        target = ASSETS / f'kin-{n}.webp'
        if install:
            shutil.copyfile(b / 'candidates' / f'{k}.webp', target)
        assert digest(target.read_bytes()) == trials[k]['sha'], target
    print(stats)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--install', action='store_true')
    run(parser.parse_args().install)
