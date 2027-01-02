"""Install checked crops and identify only superseded v1-only templates."""
import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path

from remake.local_staff import LEGACY_NAMES, WEIGHTS, PREVIOUS_WEIGHTS

BASE = 'a6a705755190a8f33851c34fe10c88f10703182c'
GAME = Path('game')
OUT = Path('docs/verification/faces87')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def previous(path):
    return subprocess.check_output(['git', 'show', BASE + ':' + path.as_posix()])


def retired():
    for culture in sorted(LEGACY_NAMES):
        for i in range(1, 6):
            pools = [dict(rows[culture][i >= 4]) for rows in (WEIGHTS, PREVIOUS_WEIGHTS)]
            if any(i in pool for pool in pools):
                continue
            # The replacement for slots 1..5 is the same position in 13..17.
            assert all(i+12 in pool for pool in pools)
            assert (GAME / f'assets/frontier/bust/local-{culture}-{i+12}.webp').is_file()
            yield f'assets/frontier/local-{culture}-{i}.webp'


def install():
    registry = GAME / 'officer-paintings.js'
    text = registry.read_text()
    updates = {}
    changes = {}
    with (OUT / 'crops.csv').open() as f:
        for row in csv.DictReader(f):
            key, side = row['key'], int(row['side'])
            folder = 'frontier' if key.startswith('kin-') else 'officers'
            rel = f'assets/{folder}/{key}.webp'
            assert rel not in changes and side >= 274
            if folder == 'frontier':
                assert side == 274 and int(key[4:]) in range(2, 33, 2)
            else:
                text, count = re.subn(rf'"{re.escape(key)}": [0-9]+,', f'"{key}": {side},', text)
                assert count == 1
            target = GAME / rel
            data = (Path('build/faces87/export') / (key + '.webp')).read_bytes()
            old = previous(target)
            assert target.read_bytes() in (old, data) and data != old
            updates[target] = data
            changes[rel] = dict(before=digest(old), after=digest(data))
    assert len(updates) == 23
    for rel in retired():
        target = GAME / rel
        old = previous(target)
        assert not target.exists() or target.read_bytes() == old
        changes[rel] = dict(before=digest(old), after=None)
        updates[target] = None
    assert len(changes) == 67
    for target, data in updates.items():
        if data is None:
            target.unlink(missing_ok=True)
        else:
            target.write_bytes(data)
    registry.write_text(text)
    (GAME / 'config/portrait-revisions.json').write_text(json.dumps(changes, indent=2, sort_keys=True)+'\n')


if __name__ == '__main__':
    install()
