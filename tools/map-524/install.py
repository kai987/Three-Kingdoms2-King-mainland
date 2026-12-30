"""Install from the frozen roster, generated sheets and the 5.20 tree, or verify all bytes."""
import csv
import json
import sys
from pathlib import Path
from prepare import b, d, read, records, sha

sys.path.insert(0, str(b))
from landmarks import aligned, feature, frame, measure, np

verify = sys.argv[1:] == ['--verify']
assert verify or not sys.argv[1:]
old = b / 'old/game'
archive = b / 'restored/game'
s20, s22, s23 = [d.parent / ('map-' + str(i)) for i in (520, 522, 523)]
roster = records(s23 / 'people.jsonl')
base = records(s22 / 'selection.jsonl')
frames = {row['id']: row['frame'] for row in base}
prior = records(s20 / 'selection.jsonl')
measurements = records(s20 / 'after.jsonl')
sets = read(d / 'sets.json')
assert sets.keys() == read(d / 'prompts.json').keys()
tiles = {(key, rec['num']): rec for key in sets for rec in records(b/'measured'/(key+'.jsonl'))}
assert set(tiles) == {(key, n) for key, ids in sets.items() for n in ids}
with (s23 / 'notes.tsv').open() as f:
    groups = {}
    for group, n, *_ in list(csv.reader(f, delimiter='\t'))[1:]:
        if group in ('restore', 'redraw', 'late') or (group == 'crown' and list(groups.values()).count('crown') < 5):
            groups[int(n)] = group
originals = np.load(s22 / 'after.npy')
vecs = list(originals)
ids = [p['id'].split('@')[0] for p in roster]
assert len(frames) == len(vecs) == len(ids) == 1224
later, rows, files, indices = {}, [], {}, {}
with (d / 'choices.tsv').open() as f:
    choices = list(csv.reader(f, delimiter='\t'))[1:]
for number, name, start, key, reason in choices:
    n, year = int(number), int(start)
    person = roster[n]
    identity, original = person['id'], person['path']
    assert person['name'] == name and person['n'] == n and identity == base[n]['id']
    group = groups[n] if not (n == 1222 and year) else 'late'
    assert (group == 'crown') == (year == 0)
    if key == '520':
        src = archive / original[1:]
        raw, crop = measurements[n], prior[n]['frame']
        assert raw['sha'] == prior[n]['sha'] and identity == prior[n]['id']
    else:
        src = b / 'tiles' / f'{key}-{n}.webp'
        raw = tiles[key, n]
        crop = frame(aligned(raw['pose']).tolist()) + [base[n]['frame'][3]]
    p = aligned(raw['pose']).tolist()
    offset, margin = measure(p, crop)
    assert offset <= .05 and margin > 0 and p[1] > -10, (name, offset, margin, p[1])
    v = feature(src, raw)
    side = raw['side']
    dst = Path('game' + original)
    if year:
        assert identity not in later
        later[identity] = [year, side, *crop]
        dst = dst.parent / 'later' / dst.name
        indices[n] = len(vecs)
        ids.append(ids[n])
        vecs.append(v)
    else:
        frames[identity] = crop
        assert side == 1254
        vecs[n] = v
    assert dst not in files
    files[dst] = src
    rows.append(dict(n=n, name=name, id=identity, year=year, group=group, key=key, reason=reason,
                     original=original, path='/'+dst.relative_to('game').as_posix(), side=side, frame=crop,
                     sha=raw['sha'], offset=round(offset,6), margin=round(margin,6), pitch=round(p[1],4),
                     points=[p[i:i+2] for i in (3,11,13,15,17,19)]))
assert {r['n'] for r in rows} == set(groups) and len(rows) == 46 and len(later) == 41
assert sum(r['key']=='520' for r in rows) == 14 and len({r['n'] for r in rows if r['year'] and r['n'] < 1220}) == 40
def pairs(vectors):
    matrix = np.stack(vectors)
    score = matrix @ matrix.T
    idx = np.asarray(ids[:len(matrix)])
    score[idx[:,None] == idx[None,:]] = -1
    return score, set(zip(*np.where(np.triu(score) >= .85)))
_, before = pairs(originals)
score, after = pairs(vecs)
for r in rows:
    i = indices[r['n']] if r['year'] else r['n']
    j = int(score[i].argmax())
    r.update(nearestId=ids[j], similarity=round(float(score[i,j]),6))
summary = dict(before=len(before), after=len(after), added=len(after-before),
               maxOffset=max(r['offset'] for r in rows), minMargin=min(r['margin'] for r in rows),
               maxSimilarity=max(r['similarity'] for r in rows),
               liuZong=round(float(score[indices[587],indices[874]]),6),
               matched=len(rows), unmatched=[], singlePass=[r['name'] for r in rows if r['key']!='520' and not all(tiles[r['key'],r['n']]['pose'])])
print(summary)
assert not after-before, after-before
def emit(path, text):
    if verify:
        assert path.read_text() == text, path
    else:
        path.write_text(text)
def registry(name, data):
    body = ',\n'.join(' "'+i+'":['+','.join(map(str,v))+']' for i,v in sorted(data.items()))
    return 'globalThis.'+name+'=Object.freeze({\n'+body+'\n});\n'
for row in roster:
    path = Path('game'+row['path'])
    assert sha(old / row['path'][1:]) == base[row['n']]['sha']
    if path not in files:
        assert sha(path) == base[row['n']]['sha'], path
for dst, src in files.items():
    if verify:
        assert sha(dst) == sha(src), dst
    elif not dst.exists() or sha(dst) != sha(src):
        if dst.exists():
            # Permit the two intermediate imperial drafts, never other local changes.
            drafts = {b/'tiles'/f'{k}-1222.webp' for k in ('sun2fix','sunlatefix')}
            assert (dst.name == 'san14-candidate-0553.webp' and any(sha(dst)==sha(x) for x in drafts)) or sha(dst)==sha(b/'old'/dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
head = (old/'officer-paintings.js').read_text().split('globalThis.PortraitFraming=')[0].replace('Map 5.22','Map 5.24')
emit(Path('game/officer-paintings.js'), head + registry('PortraitFraming',frames) +
     '// First calendar year, source width, then the same framing fields as above.\n' + registry('PortraitLater',later))
emit(Path('game/court-rulers.js'), (old/'court-rulers.js').read_text().replace('"san14-candidate-0554": 1246','"san14-candidate-0554": 1254'))
css = (old/'portraits.css').read_text().split('/* Map 5.22')[0]+'/* Map 5.24 · generated by tools/map-524/install.py */\n'
for i, label in enumerate(['x','y','crop']):
    for v in sorted({row[i] for row in frames.values()} | {row[i+2] for row in later.values()}):
        if i == 2:
            css += f'img[data-face-crop="s{v}"]{{--face-half:{v/20:g}%;--face-zoom:{1000/v:.10f}}}\n'
        else:
            css += f'img[data-face-{label}="{v}"]{{--face-{label}:{v/10:g}%}}\n'
emit(Path('game/portraits.css'), css)
for key in sets:
    for folder, ext in [('meta','.json'),('measured','.jsonl')]:
        (d/folder).mkdir(exist_ok=True)
        emit(d/folder/(key+ext), (b/folder/(key+ext)).read_text())
for name, data in [('results', rows),('metrics',summary)]:
    emit(d/(name+'.json'),json.dumps(data, ensure_ascii=False, indent=1)+'\n')
for folder, ext in [('ref','.jpg'),('raw','.png')]:
    names = [key+('.png' if key in ('sun_even','sun_late_even') else ext) for key in sorted(sets)]
    emit(d/('SHA256-'+folder),''.join(sha(b/folder/name)+'  '+name+'\n' for name in names))
