"""Install reviewed native crops and retain the original CDN baseline for every revision."""
import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path

BASE = '8c0369e0399f1622c78cbf726448a8ed593a1a6f'
GAME = Path('game')
OUT = Path('docs/verification/faces89')
STAGE = Path('build/faces89/export')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def previous(path):
    return subprocess.check_output(['git', 'show', BASE + ':' + path.as_posix()])


def square(data):
    assert data[12:16] == b'VP8 '
    w, h = [int.from_bytes(data[i:i+2], 'little') & 16383 for i in (26, 28)]
    assert w == h and w >= 224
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
            kin = key.startswith('kin-')
            folder = 'frontier/bust' if kin else 'officers'
            rel = f'assets/{folder}/{key}.webp'
            assert rel not in delta
            assert side >= 274
            spaces = '' if kin else ' '
            text, count = re.subn(rf'"{re.escape(key)}":{spaces}[0-9]+,', f'"{key}":{spaces}{side},', text)
            assert count == 1
            target = GAME / rel
            data = (STAGE/(key+'.webp')).read_bytes()
            old = previous(target)
            assert target.read_bytes() in (old, data) and data != old
            assert side == square(data)
            updates[target] = data
            before = digest(old)
            after = digest(data)
            delta[rel] = dict(before=before, after=after, priorSide=square(old), side=side)
            if rel in changes:
                assert changes[rel]['after'] == before
                before = changes[rel]['before']
            changes[rel] = dict(before=before, after=after)
    assert len(delta) == 22
    updates[registry] = text.encode()
    updates[config] = (json.dumps(changes, indent=2, sort_keys=True)+'\n').encode()
    for target in (registry, config):
        assert target.read_bytes() in (previous(target), updates[target])
    for target, data in updates.items():
        target.write_bytes(data)
    write(OUT/'changes.json', delta)


if __name__ == '__main__':
    install()
