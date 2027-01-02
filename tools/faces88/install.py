"""Install reviewed native crops and retain the original CDN baseline for every revision."""
import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path

BASE = '55379ca696b464e2327e2f8dcb7615ecec892d75'
GAME = Path('game')
OUT = Path('docs/verification/faces88')
STAGE = Path('build/faces88/export')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def previous(path):
    return subprocess.check_output(['git', 'show', BASE + ':' + path.as_posix()])


def square(data):
    assert data[12:16] == b'VP8 '
    w, h = [int.from_bytes(data[i:i+2], 'little') & 16383 for i in (26, 28)]
    assert w == h and w >= 274
    return w


def write(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False)+'\n')


def install():
    registry = GAME/'officer-paintings.js'
    config = GAME/'config/portrait-revisions.json'
    text = previous(registry).decode()
    changes = json.loads(previous(config))
    delta = {}
    updates = {}
    with (OUT/'crops.csv').open() as f:
        for row in csv.DictReader(f):
            key, side = row['key'], int(row['side'])
            ruler = key in {'world-matsura-chief', 'world-okjeo-chief'}
            folder = 'court/rulers' if ruler else 'officers'
            rel = f'assets/{folder}/{key}.webp'
            assert rel not in delta
            if ruler:
                assert side == 1080
            else:
                text, count = re.subn(rf'"{re.escape(key)}": [0-9]+,', f'"{key}": {side},', text)
                assert count == 1
            target = GAME / rel
            data = (STAGE/(key+'.webp')).read_bytes()
            old = previous(target)
            assert target.read_bytes() in (old, data) and data != old
            assert side == square(data)
            if ruler:
                thumb = target.parent/'thumb'/target.name
                thumb_data = (STAGE/('thumb-'+key+'.webp')).read_bytes()
                assert thumb.read_bytes() in (previous(thumb), thumb_data)
                updates[thumb] = thumb_data
            updates[target] = data
            before = digest(old)
            after = digest(data)
            delta[rel] = dict(before=before, after=after, priorSide=square(old), side=side)
            if rel in changes:
                assert changes[rel]['after'] == before
                before = changes[rel]['before']
            changes[rel] = dict(before=before, after=after)
    assert len(delta) == 15
    updates[registry] = text.encode()
    updates[config] = (json.dumps(changes, indent=2, sort_keys=True)+'\n').encode()
    for target in (registry, config):
        assert target.read_bytes() in (previous(target), updates[target])
    for target, data in updates.items():
        target.write_bytes(data)
    write(OUT/'changes.json', delta)


if __name__ == '__main__':
    install()
