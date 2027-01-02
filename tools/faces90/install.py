"""Reproduce reviewed crops, preserve CDN digests, and replace files atomically."""
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess

BASE = 'a27a346b301a472b9552602e9b89e5e64aae28b8'
OUT = Path('docs/verification/faces90')
BUILD = Path('build/faces90')
GAME = Path('game')
SUBJECTS = json.loads((OUT / 'subjects.json').read_text())
REGISTRY = GAME / 'officer-paintings.js'
REVISIONS = GAME / 'config/portrait-revisions.json'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def previous(path):
    return subprocess.check_output(['git', 'show', f'{BASE}:{path}'])


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')


def side(data):
    assert data[12:16] == b'VP8 '
    w, h = [int.from_bytes(data[i:i+2], 'little') & 16383 for i in (26, 28)]
    assert w == h
    return w


def export(row, dest):
    sheet = OUT / 'raw' / (row['sheet'] + '.png')
    x, y, n = (int(row[k]) for k in ('x', 'y', 'side'))
    assert x % 2 == y % 2 == 0 and x >= 0 and y >= 0 and n >= 274
    subprocess.run(['cwebp', '-quiet', '-crop', str(x), str(y), str(n), str(n),
                    '-m', '6', '-q', '92', str(sheet), '-o', str(dest)], check=True)
    data = dest.read_bytes()
    assert side(data) == n
    return data


def install():
    for directory in ('old', 'export'):
        (BUILD / directory).mkdir(parents=True, exist_ok=True)
    reg = previous(REGISTRY).decode()
    revisions = json.loads(previous(REVISIONS))
    with (OUT / 'crops.csv').open() as f:
        selected = [r for r in csv.DictReader(f) if r['selected'] == '1']
    crops = {r['key']: r for r in selected}
    assert len(selected) == len(crops) == len(SUBJECTS) == 20
    updates, delta = {}, {}
    for t in SUBJECTS:
        key, path = t['key'], Path(t['file'])
        assert path.stem == t['k']
        row = crops[key]
        gap = int(row['hair']) - int(row['y'])
        n = int(row['side'])
        assert 5 * n <= 100 * gap <= 10 * n
        name = key + '.webp'
        old = previous(path)
        assert digest(old) == t['sha']
        (BUILD / 'old' / name).write_bytes(old)
        raw = export(row, BUILD / 'export' / name)
        if key.startswith(('C', 'D')):
            assert n == side(old) == 274 and row['sheet'].startswith('sheet')
        else:
            pattern = rf'"{re.escape(path.stem)}": {side(old)},'
            reg, count = re.subn(pattern, f'"{path.stem}": {n},', reg)
            assert count == 1
        before, after = digest(old), digest(raw)
        assert before != after and path.read_bytes() in (old, raw)
        rel = str(path.relative_to(GAME))
        delta[rel] = dict(before=before, after=after, priorSide=side(old), side=n)
        if rel in revisions:
            assert revisions[rel]['after'] == before
            before = revisions[rel]['before']
        revisions[rel] = dict(before=before, after=after)
        updates[path] = raw
    updates[REGISTRY] = reg.encode()
    updates[REVISIONS] = (json.dumps(revisions, indent=2, sort_keys=True)+'\n').encode()
    for path in (REGISTRY, REVISIONS):
        assert path.read_bytes() in (previous(path), updates[path])
    assert len(delta) == 20
    for path, data in updates.items():
        if path.read_bytes() != data:
            # Existing galleries can have hard links to the old file.
            temp = path.with_suffix(path.suffix + '.faces90')
            temp.write_bytes(data)
            temp.replace(path)
    write(OUT / 'changes.json', delta)


if __name__ == '__main__':
    install()
