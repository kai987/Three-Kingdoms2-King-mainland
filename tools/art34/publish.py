"""Validate the chosen direct crops against the frozen registry before installing them."""
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from remake.local_staff import HOME_WEIGHTS, WEIGHTS

base = '2f89e6e4a1320311965024b16ba1504d24559ffb'
work = Path('build/art34')
docs = Path('docs/verification/art34')
registry = docs.parent / 'art31'
assets = Path('game/assets')


def frozen(name):
    return json.loads(subprocess.check_output(['git', 'show', f'{base}:{registry}/{name}.json']))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def lines(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('],"', '],\n"') + '\n'


def read(path):
    return json.loads(path.read_text())


def zone(x, y):
    return 4 + (x >= 10) - (x <= -10) - 3*(y >= 10)


def log(*args):
    print(*args)
    report.append(' '.join(map(str, args)))


def hashes(paths):
    return ''.join(f'{sha(path)}  {path.relative_to(work)}\n' for path in sorted(paths))


report, outputs = [], {}
previous = frozen('portraits')
selected = frozen('selected')
rows = read(work/'rows.json')
targets = {k for k, row in rows.items() if row['n'] < 274}
assert len(targets) == 1139 and len(rows) == 1240
pages, trials, choices = {}, {}, {}
for f in sorted(work.glob('pages*.json')):
    batch = read(f)
    assert pages.keys().isdisjoint(batch)
    pages.update(batch)
    outputs[docs/f.name] = f.read_text()
# Two rejected canvases are archived whole. p062 was redrawn under the same layout.
assert {f.stem for f in (work/'rejected').glob('*.png')} == {'p062','y001'}
assert pages.pop('y001') == pages['v001']
assert pages.keys() == {f.stem for f in (work/'raw').glob('*.png')}
for p, ids in sorted(pages.items()):
    table = read(work/'trials'/(p+'.json'))
    assert 1 <= len(ids) <= 12 and len(ids) == len(table)
    assert sha(work/'raw'/(p+'.png')) != sha(work/'ref'/(p+'.png'))
    for i, person in enumerate(ids, 1):
        key = f'{p}-{i:02}'
        v = table[key]
        assert v['person'] == person and person in targets
        assert sha(work/'candidates'/(key+'.webp')) == v['sha']
        trials[key] = v
        if not v['issues']:
            choices.setdefault(person, key)
# A reviewed retake may supersede an eligible first pass. Never waive a threshold.
for person, candidate in json.loads(Path(__file__).with_name('reviewed.json').read_text()).items():
    if candidate in trials:
        assert trials[candidate]['person'] == person and not trials[candidate]['issues']
        choices[person] = candidate
assert choices == read(work/'best.json') and choices.keys() == targets
assert sum(k.startswith('clerk-') for k in choices) == 4
assert len(set(choices.values())) == 1139
assert not (work/'offsets.json').exists()
outputs[docs/'best.json'] = (work/'best.json').read_text()
outputs[docs/'originals.sha256'] = hashes((work/'raw').glob('*.png'))
outputs[docs/'rejected.sha256'] = hashes((work/'rejected').glob('*.png'))
outputs[docs/'references.sha256'] = hashes((work/'ref').glob('*.png'))
outputs[docs/'before.sha256'] = hashes((work/'before').glob('*.webp'))
csvfile = io.StringIO()
writer = csv.writer(csvfile, lineterminator='\n')
writer.writerow('cell person accepted reason old_crop yaw pitch roll_delta yaw_delta pitch_delta shift_fraction old_gap gap match sha256'.split())
for key, v in trials.items():
    person = v['person']
    a,b,c = v.get('delta', ('','',''))
    writer.writerow([key, person, int(key == choices[person]), '+'.join(v['issues']),
                     rows[person]['n'], v.get('x'), v.get('y'), c,a,b, v.get('shift'),
                     *v.get('gap', ('','')), v.get('match'), v['sha']])
outputs[docs/'trials.csv'] = csvfile.getvalue()

active, directions, features, updates = {}, {}, {}, []
weights = {f'local-{group}-{i}': w for group, pair in WEIGHTS.items()
           for row in pair for i, w in row}
for old, row in previous.items():
    path = assets/row[0]
    person = path.stem
    current = sha(path)
    h = old
    if person in rows:
        assert rows[person]['h'] == old == sha(work/'before'/(person+'.webp'))
        before = zone(*row[2:4])
        if person in choices:
            key = choices[person]
            v = trials[key]
            sheet, number = key.split('-')
            i = int(number)-1
            h = v['sha']
            assert h not in previous and current in (old,h), path
            assert not v['issues'] and v['match'] >= .72 and v['shift'] <= .02
            assert max(map(abs, v['delta'])) <= 2
            assert v['zone'] == before
            row = [row[0], key, v['x'], v['y'], sheet, i, 362*(i%4)+44, 362*(i//4)+44, 274, 274]
            updates.append((work/'candidates'/(key+'.webp'), path, h))
        assert row[8] >= row[9] == 274
        x, y = row[2:4]
        assert abs(x) <= 25 and -10 < y <= 16
        if abs(x) < 10:
            assert (y < 5 if person in weights else y <= 0)
        assert zone(x, y) == before
        directions[person] = before
        features[person] = np.load(work/'features'/(h+'.npy'))
        if person in weights:
            assert selected[person][1] == before and selected[person][4:] == [old, weights[person]]
            selected[person] = [row[1], before, x,y,h,weights[person]]
    if h == old:
        assert current == old, path
    assert h not in active
    active[h] = row
assert len(active) == len(previous) == 1275 and len(selected) == len(weights) == 1220
assert len(directions) == 1240 and len(updates) == 1139
outputs[registry/'portraits.json'] = lines(active)
outputs[registry/'selected.json'] = lines(selected)

log('original sheets', len(pages), 'trials', len(trials), 'accepted', len(choices))
log('selected by pass', dict(Counter(k[0] for k in choices.values())))
log('candidate flags', dict(Counter(f for v in trials.values() for f in v['issues'])))
log('unchanged clerks', len(rows)-len(updates), 'other records unchanged', len(active)-len(rows))
chosen = [trials[k] for k in choices.values()]
for i, name in enumerate(('yaw','pitch','roll')):
    delta = [abs(v['delta'][i]) for v in chosen]
    log(name, 'abs delta median/max degrees', round(float(np.median(delta)),6), max(delta))
log('max eye/chin displacement in pixels', round(max(v['shift'] for v in chosen)*274,4))
log('min paired similarity', min((v['match'],v['person']) for v in chosen))
gaps = np.array([v['gap'] for v in chosen if v['person'].startswith('local-')])
assert gaps.shape == (1135,2)
log('regional headroom min/median/max pixels', np.percentile(gaps[:,1], [0,50,100]).tolist(),
    'max abs change', int(abs(gaps[:,1]-gaps[:,0]).max()))
log('home old/new gaps', [(v['person'],v['gap']) for v in chosen if v['person'].startswith('clerk-')])
log('max abs yaw', max(abs(r[2]) for r in active.values() if Path(r[0]).stem in directions))
officers = read(docs.parent/'turn25/officers.json')
ref = Counter(item[0] for item in officers.values())
ref[4] += ref.pop(1)
for gender, group in enumerate(HOME_WEIGHTS):
    home = {f'clerk-{i:02}':w for i,w in enumerate(group, 8 if gender else 1)}
    regional = [{f'local-{culture}-{i}':w for i,w in pair[gender]} for culture,pair in WEIGHTS.items()]
    for name, pools in [('home', [home]), ('regional', regional)]:
        counts = Counter()
        for table in pools:
            assert sum(table.values()) == 10000 and min(table.values()) > 0
            for k, weight in table.items():
                counts[directions[k]] += weight
        pct = [counts[i]/(100*len(pools)) for i in range(6)]
        err = max(abs(value-100*ref[i]/len(officers)) for i,value in enumerate(pct))
        assert counts[1] == 0 and err < 1
        log(name, ['male','female'][gender], [round(v,4) for v in pct], 'max pp', round(err,4))

def peak(group):
    people = [p for p in features if p.split('-')[1] == group] if group else [
        p for p in features if p.startswith('clerk-')]
    assert len(people) == 20
    matrix = np.stack([features[p] for p in people])
    sims = matrix @ matrix.T
    return max((round(float(sims[i,j]),6), people[i], people[j]) for i in range(20) for j in range(i))

for area, result in [('home',peak(None)), ('regional',max(map(peak,WEIGHTS)))]:
    log(area, 'max within group similarity', *result)
    assert result[0] < .85, result
outputs[docs/'results.txt'] = '\n'.join(report)+'\n'
if sys.argv[1:] == ['--install']:
    for src, dest, h in updates:
        shutil.copyfile(src, dest)
    for f, content in outputs.items():
        f.write_text(content)
for f, content in outputs.items():
    assert f.read_text() == content, f
for src, dest, h in updates:
    assert sha(dest) == h, dest
