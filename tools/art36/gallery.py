"""Build an offline portrait review from the installed encodes and their baseline."""

import json
from pathlib import Path
import shutil
from plan import b, d, read
from publish import ASSETS, original, digest

out = Path('build/art31/local/kin36')
(out / 'before').mkdir(exist_ok=True, parents=True)
(out / 'after').mkdir(exist_ok=True)
before = original()
slots = read(d / 'slots.json')
selected = read(d / 'selected.json')
trials = read(b / 'trials.json')
rows = []
for n in range(33, 361):
    key = f'kin-{n}'
    f = key + '.webp'
    t = trials[selected[str(n)]]
    assert t['n'] == n and digest((ASSETS / f).read_bytes()) == t['sha']
    (out / 'before' / f).write_bytes(before[n])
    shutil.copyfile(ASSETS / f, out / 'after' / f)
    rows.append(
        dict(
            id=key,
            cell=selected[str(n)],
            **slots[str(n)],
            yaw=round(t['x'], 2),
            pitch=round(t['y'], 2),
            gap=t['gap'],
            zone=t['z'],
        )
    )
template = Path(__file__).with_name('gallery.html').read_text()
(out / 'index.html').write_text(template.replace('/*DATA*/', json.dumps(rows, ensure_ascii=False)))
print(out / 'index.html')
