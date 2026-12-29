"""Check from the frozen inputs before installing any assets. Default is read-only."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

import numpy as np

from remake.local_staff import HOME_WEIGHTS, WEIGHTS

work = Path('build/art32')
docs = Path('docs/verification/art32')
manifest = docs.parent / 'art31'
assets = Path('game/assets')


def read(file):
    return json.loads(file.read_text())


def zone(x, y):
    return 4 + (x >= 10) - (x <= -10) - 3*(y >= 10)


def lines(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('],"', '],\n"') + '\n'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


choices = read(Path(__file__).with_name('choices.json'))
base = read(work / 'base.json')
poses = read(work / 'poses.json')
boxes = read(work / 'boxes.json')
vectors = dict(np.load(work / 'vectors.npz'))
views = read(work / 'views.json')
home = choices['home']
new = choices['regional']
slots = read(docs / 'slots.json')
for character, choice in new.items():
    sheet, cell = choice.rsplit('-', 1)
    assert slots[sheet][int(cell) - 1] == character, (character, choice)
assert len(home) == 20 and all(key.startswith('local-') for key in new)
pool = {f'clerk-{i:02}': key for i, key in enumerate(home, 1)}
pool.update(new)
weights = {f'local-{group}-{i}': w for group, pair in WEIGHTS.items()
           for row in pair for i, w in row}
active, selected, updates, directions = {}, {}, {}, {}
report = []


def log(*parts):
    report.append(' '.join(map(str, parts)))


for before, row in base.items():
    path, old_key = row[:2]
    person = Path(path).stem
    if person not in weights and not person.startswith('clerk-'):
        assert digest(assets / path) == before
        active[before] = row
        continue
    local = person in weights
    if not local:
        assert digest(work / 'baseline' / Path(path).name) == before
    key = pool.get(person, old_key)
    x, y, sha = poses[key]
    assert x is not None and abs(x) <= 25 and -10 < y <= 16, (person, x, y)
    if abs(x) < 10:
        assert (y < 5 if local else y <= 0), (person, x, y)
    assert boxes[key][-1] == 274
    if not local:
        assert boxes[key][-2] >= 250
    chin = np.mean([v[10] for v in views[key] if v])
    assert .48 <= chin <= .80, (person, key, chin)
    assert sha not in active and key not in updates
    src = work / 'pack' / (key + '.webp')
    assert digest(src) == sha
    updates[key] = (src, assets / path, sha)
    active[sha] = [path, key, x, y, *boxes[key]]
    directions[person] = zone(x, y)
    if local:
        selected[person] = [key, zone(x, y), x, y, sha, weights[person]]

assert len(active) == len(base) == 1275 and len(selected) == len(weights) == 1220
assert len(directions) == len(updates) == 1240 and pool.keys() <= directions.keys()
log('candidates', len(boxes), 'selected', len(updates), 'full size', 274)
for name, keys in [('home', home), ('regional', [item[0] for item in selected.values()])]:
    sides = [boxes[k][4] for k in keys]
    jaw = [np.mean([v[10] for v in views[k] if v]) for k in keys]
    log(name, 'chin min, median, max', np.percentile(jaw, [0, 50, 100]).round(5).tolist())
    angles = [poses[k][:2] for k in keys]
    front = [y for x,y in angles if abs(x) < 10]
    log(name, 'crop', min(sides), max(sides), 'upsampled', sum(n < 274 for n in sides),
        'max |yaw|', max(abs(x) for x,y in angles), 'pitch range', min(y for x,y in angles),
        max(y for x,y in angles), 'front pitch max', max(front), 'front count', len(front))

officers = read(docs.parent / 'turn25/officers.json')
ref = Counter(item[0] for item in officers.values())
ref[4] += ref.pop(1)
log('officers', len(officers), 'left/up front/up right/up left front right', [ref[i] for i in range(6)])
for gender, group in enumerate(HOME_WEIGHTS):
    home_weights = {f'clerk-{i:02}': w for i,w in enumerate(group, 8 if gender else 1)}
    regional = [{f'local-{culture}-{i}': w for i,w in pair[gender]}
                for culture, pair in WEIGHTS.items()]
    for name, pools in [('home', [home_weights]), ('regional', regional)]:
        counts = Counter()
        for table in pools:
            assert sum(table.values()) == 10000 and min(table.values()) > 0
            for key, w in table.items():
                counts[directions[key]] += w
        pct = [counts[i] / (100 * len(pools)) for i in range(6)]
        err = max(abs(value - 100 * ref[i] / len(officers)) for i,value in enumerate(pct))
        assert counts[1] == 0 and err < 1, (name, gender, pct)
        log(name, ['male','female'][gender], [round(v,4) for v in pct], 'max pp', round(err,4))


def compare(keys):
    a = np.stack([vectors[k] for k in keys])
    sims = (a @ a.T)[np.triu_indices(len(keys), 1)]
    return np.array([sims.mean(), sims.max()])


old = [f'before-clerk-{i:02}' for i in range(1, 21)]
for name, part in [('male', slice(0,7)), ('female', slice(7,20)), ('all', slice(0,20))]:
    previous, now = compare(old[part]), compare(home[part])
    log(name, 'mean/max similarity', previous.astype(float).round(6).tolist(), '->', now.astype(float).round(6).tolist())
    if name != 'all':
        assert (now < previous).all()
highest = max((float(compare([selected[f'local-{group}-{i}'][0] for row in pair
                             for i,w in row])[1]), group) for group,pair in WEIGHTS.items())
log('regional peak', *highest)
assert highest[0] < .85
unused = ['candidate,yaw,pitch,sha256'] + [
    ','.join(map(str, (k, *poses[k]))) for k in sorted(boxes.keys() - updates.keys())]
outputs = {manifest/'portraits.json': lines(active), manifest/'selected.json': lines(selected),
           docs/'results.txt': '\n'.join(report)+'\n', docs/'unused.csv': '\n'.join(unused)+'\n'}
print(outputs[docs/'results.txt'], end='')
if sys.argv[1:] == ['--install']:
    for src, dest, sha in updates.values():
        shutil.copyfile(src, dest)
    for file, content in outputs.items():
        file.write_text(content)
for file, content in outputs.items():
    assert file.read_text() == content, file
for src, dest, sha in updates.values():
    assert digest(dest) == sha, dest
