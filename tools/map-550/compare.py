"""Reconstruct the paired tables using the immutable observations or a fresh run."""
import csv
import gzip
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

work = Path('build/m550')
docs = Path('docs/verification/map-550')
raw = docs/'observations.json.gz'
verify = '--capture' not in sys.argv and '--select' not in sys.argv
from_archive = verify and '--disk' not in sys.argv
archive = json.loads(gzip.decompress(raw.read_bytes())) if from_archive else {}
primary = sorted(p.stem+'-'+m for index in ('campaigns','supplements')
                 for name in json.loads(Path(f'game/data/{index}/index.json').read_text())['catalogs']
                 for p in [Path(name)] for m in ('regional','world'))
assert len(set(primary)) == len(primary) == 60
frozen = {Path(k).name: h for h,k in (r.split() for r in (docs.parent/'map-549/runs.sha256').read_text().splitlines())
          if k.startswith('final-549/')}
with (docs.parent/'map-547-b/values.tsv').open() as f:
    names = {r['人物ID']:r['姓名'] for r in csv.DictReader(f, delimiter='\t') if r['改动'] != '维持'}
assert len(names) == 34 and len(frozen) == 12
runs, missing = [], []
pilot_diffs = []
summary = [['剧本-模式','种子','旬','异主城','城数变化势力','兵源差≥10%','库粮差≥10%','关系变化','抽签次数差','太守差','民政官差','军备官差']]
posts = [['剧本-模式','势力','项目','基线','实机']]
metrics = ['count','army','grain','gold','land','industry']
detail = [['剧本-模式','势力','在籍调整者','旬', *metrics, '兵源标记','库粮标记']]
repeat = [['剧本-模式','势力','2026','2027','2028','同向']]
selected = {}
totals = Counter()


def read(key):
    if not from_archive and (work/key).is_file():
        archive[key] = (work/key).read_text()
    if key not in archive:
        missing.append(key)
        return None
    digest = sha256(archive[key].encode()).hexdigest()
    runs.append(f'{digest}  {key}')
    return json.loads(archive[key])


def compare(a,b):
    return a if a == b else f'{a}→{b}'


def flags(a,b):
    if a == b:
        return ''
    if not a:
        return '零转正'
    return '≥10%' if abs(b-a)*10 >= a else ''


def nums(r):
    return [r['troops']+r['reserves'] if k == 'army' else r[k] for k in metrics]


def owners(r):
    return {i:g for f in r['factions'].values() for i,g in f['governors'].items()}


def diff(a,b):
    return sum(a.get(i) != b.get(i) for i in a.keys() | b.keys())


def pair(key,seed):
    file = f'{key}-{seed}.json'
    a,b = (read(f'{stage}/{file}') for stage in ('before','after'))
    if seed == 2026 and key != '211-07-tongguan-world':
        if read(f'pilot/{file}') != a:
            pilot_diffs.append(file)
    if not a or not b:
        return {}
    if seed == 2026 and file in frozen:
        assert sha256(archive['pilot/'+file].encode()).hexdigest() == frozen[file], file
    for k in ('owners','relations','distribution','draws'):
        assert a[0][k] == b[0][k], (file,k)
    if len(a) != 3 or len(b) != 3:
        missing.append((file,'early stop'))
        return {}
    opening = a[0]['factions']
    people = {}
    for pid,(faction,_) in a[0]['distribution'].items():
        if pid in names:
            people.setdefault(faction, []).append(names[pid])
    diffs = {}
    for x,y in zip(a,b,strict=True):
        t = x['turn'] - a[0]['turn']
        assert t in (0,3,6) and x['turn'] == y['turn'] and x['date'] == y['date']
        assert x['phase'] == y['phase'] == 'city' and x['factions'].keys() == y['factions'].keys() == opening.keys()
        count = Counter()
        for faction, r in x['factions'].items():
            s = y['factions'][faction]
            v,w = nums(r),nums(s)
            if not t:
                assert v == w and r['reserves'] == s['reserves'] and r['members'] == s['members'], (file,faction)
                for metric in ('civil','military','topLand','topTrade','topGift','topPact','tactical'):
                    if r[metric] != s[metric]:
                        count[metric] += 1
                        if seed == 2026:
                            posts.append([key,faction,metric,r[metric] or '-',s[metric] or '-'])
                if seed == 2026:
                    for city, governor in r['governors'].items():
                        new = s['governors'][city]
                        if governor != new:
                            posts.append([key,faction,'governor@'+city, governor, new])
            elif t == 6:
                diffs[faction] = (v[0],w[0])
                if seed == 2026 and (abs(w[0]-v[0]) >= 5 or min(v[0],w[0]) == 0 and max(v[0],w[0]) >= 3):
                    selected.setdefault(key, set()).add(faction)
            marks = [flags(v[i],w[i]) for i in (1,2)]
            count['army'] += marks[0] == '≥10%'
            count['grain'] += marks[1] == '≥10%'
            count['cities'] += v[0] != w[0]
            if seed == 2026:
                if t == 6:
                    totals.update(counted=1, from_zero='零转正' in marks, affected=faction in people)
                if v != w or faction in people:
                    detail.append([key,faction,'、'.join(people.get(faction,[])) or '-',t,
                                   *map(compare,v,w),*(m or '-' for m in marks)])
        summary.append([key,seed,t,diff(x['owners'],y['owners']),count['cities'],count['army'],count['grain'],
                        diff(x['relations'],y['relations']),y['draws']-x['draws'],diff(owners(x),owners(y)),
                        count['civil'],count['military']])
    return diffs


main = {key:pair(key,2026) for key in primary}
if missing:
    raise SystemExit(f'Unpaired: {missing}')
if '--select' in sys.argv:
    print(*sorted(selected))
    sys.exit()
for key, ids in sorted(selected.items()):
    check = [main[key], pair(key,2027), pair(key,2028)]
    if missing:
        raise SystemExit(f'Unpaired: {missing}')
    for f in sorted(ids):
        counts = [row[f] for row in check]
        consistent = all(x < y for x,y in counts) or all(x > y for x,y in counts)
        repeat.append([key,f,*(compare(*c) for c in counts),'是' if consistent else '否'])


def emit(name,s):
    if verify:
        assert (docs/name).read_text() == s, name
    else:
        (docs/name).write_text(s)


assert not pilot_diffs, pilot_diffs
assert not missing and len(archive) == len(runs) == 59 + 120 + 4*len(selected)
for name, rows in [('balance',summary),('factions',detail),('appointments',posts),('follow-up',repeat)]:
    emit(name+'.tsv', ''.join('\t'.join(map(str,r))+'\n' for r in rows))
emit('runs.sha256','\n'.join(sorted(runs))+'\n')
if not verify:
    raw.write_bytes(gzip.compress(json.dumps(archive, ensure_ascii=False, sort_keys=True).encode(), mtime=0))
print('files', len(runs), 'unpaired', missing, 'pilot changes', pilot_diffs, 'verified 5.49', len(frozen))
print('primary', dict(totals), 'repeated cases', len(selected), 'flagged factions', len(repeat)-1)
for t in (0,3,6):
    rows = [r for r in summary[1:] if r[1:3] == [2026,t]]
    print('turn',t, 'cases',len(rows), 'owners differ',sum(bool(r[3]) for r in rows),
          'relations differ',sum(bool(r[7]) for r in rows),'sums', [sum(r[n] for r in rows) for n in (3,4,5,6,9,10,11)])
