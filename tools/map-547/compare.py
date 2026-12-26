"""Independent replay comparison. No imports from the game engine."""
from collections import Counter
import base64
import csv
import hashlib
import json
from pathlib import Path
import zlib

root = Path('build/m547')
docs = Path('docs/verification/map-547')
cases = [Path('game/data') / rel for kind in ('campaigns', 'supplements')
         for rel in json.loads(Path('game/data', kind, 'index.json').read_text())['catalogs']]
assert len(set(cases)) == len(cases) == 30
stages = ('before', 'after', 'final')
metrics = ['count', 'members', 'strength', 'reserves', 'gold', 'grain', 'land', 'industry']
opening = ['civil', 'military', 'topLand', 'topTrade', 'topGift', 'topPact', 'tactical']


def table(name, rows):
    with (docs/name).open('w') as f:
        csv.writer(f, delimiter='\t', lineterminator='\n').writerows(rows)


def difference(a,b):
    return a if a == b else f'{a}→{b}'


def saved_digest(path):
    # The compression stream encodes Python dict order. Compare the entire
    # decoded state instead; audit.py separately checks the signed envelope.
    content = json.loads(path.read_text())
    state = json.loads(zlib.decompress(base64.b64decode(content['deflate'])))
    return hashlib.sha256(json.dumps(state,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def changes(a,b):
    return sorted(k for k in set(a)|set(b) if a.get(k) != b.get(k))


def number(row, field):
    return row['troops'] + row['reserves'] if field == 'strength' else row[field]


def flagged(old, new, field):
    a, b = number(old,field), number(new,field)
    if a == 0:
        return field+'(0→+)' if b else ''
    return field if 10*abs(a-b) >= a else ''


def follow_up(raw, skipped):
    rows = [['scenario','mode','faction','seed','elapsed','nickname','opening_count','cities',
             'strength','grain','draws','owner_changes']]
    samples = [('194-06','realm_zhangbei'),('212-12','gongsun'),('215-08','wu')]
    samples.extend((s,'wei') for s in ('202-06','207-09','209-06','212-06','219-07'))
    for stem,faction in samples:
        mode = 'regional' if faction=='wei' else 'world'
        for seed in (2026,2027,2028):
            paths = [root/stage/f'{stem}-{mode}-{seed}.json' for stage in ('before','final')]
            if seed != 2026:
                raw.extend(paths)
            if not all(path.exists() for path in paths):
                skipped.append([stem,mode,seed,'follow-up missing'])
                continue
            before,final = [json.loads(p.read_text()) for p in paths]
            if not all([r['turn'] for r in run]==[1,4,7] and run[-1]['phase']!='finished'
                       for run in [before,final]):
                skipped.append([stem,mode,seed,'follow-up incomplete'])
                continue
            for k in ('owners','distribution','draws','relations','date'):
                assert before[0][k]==final[0][k],(stem,seed,k)
            for f,a in before[0]['factions'].items():
                b = final[0]['factions'][f]
                assert all(number(a,k)==number(b,k) for k in metrics)
            for n in (1,2):
                a,b = before[n],final[n]
                x,y = a['factions'][faction],b['factions'][faction]
                rows.append([stem,mode,faction,seed,3*n,x['name'],before[0]['factions'][faction]['count'],
                             *[difference(number(x,k),number(y,k)) for k in ('count','strength','grain')],
                             difference(a['draws'],b['draws']),len(changes(a['owners'],b['owners']))])
    table('follow-up.tsv',rows)


def run():
    scenarios = [['劇本','模式','勢力','涉及勢力','涉及人數','首輪改兵人數','首輪預備變動勢力',
                  '最終改兵人數','太守變動城數','內政官變動','軍事官變動','三旬城主差','六旬城主差',
                  '三旬關係差','六旬關係差','六旬兵源差≥10%','六旬庫糧差≥10%','六旬抽數差',
                  '六旬城數變動（原→現）']]
    factions = [['scenario','mode','faction','name','reviewed','trial_reserves','governors',*opening,
                 *[f'{t}_{m}' for t in (0,3,6) for m in metrics],'flags_3','flags_6']]
    details = [['scenario','mode','elapsed','key','id','before','final']]
    skipped = [['scenario','mode','stage','stop']]
    totals = Counter()
    raw = []
    for path in cases:
        data = json.loads(path.read_text())
        names = {r['person_id']:r['name'] for r in data['people']}
        ids = {r['runtime_id']:r['name'] for r in data['people']}
        names.update(ids)
        def label(value):
            return names.get(value,value) or '-'
        for mode in ('regional','world'):
            key = path.stem+'-'+mode
            files = [root/stage/(key+'-2026.json') for stage in stages]
            raw.extend(files)
            records = []
            for stage, filename in zip(stages,files):
                if not filename.exists():
                    skipped.append([path.stem,mode,stage,'missing'])
                    continue
                turns = json.loads(filename.read_text())
                if [v['turn'] for v in turns] != [1,4,7] or turns[-1]['phase']=='finished':
                    skipped.append([path.stem,mode,stage,f"{turns[-1]['turn']} {turns[-1]['phase']}"])
                    continue
                records.append(turns)
            if len(records)!=3:
                continue
            base, trial, final = records
            for k in ('owners','distribution','draws','relations','phase','date'):
                assert base[0][k]==final[0][k],(key,k)
            pairs = list(zip(base,final))
            start, test, end = [r[0]['factions'] for r in records]
            ns = Counter()
            ns['first'] = len(changes(base[0]['distribution'],trial[0]['distribution']))
            ns['redistributed'] = int(ns['first'] > 0)
            ns['final'] = len(changes(base[0]['distribution'],final[0]['distribution']))
            ns['cases'] = 1
            for n,(a,b) in enumerate(pairs):
                assert a['date']==b['date'] and a['factions'].keys()==b['factions'].keys()==start.keys()
                for k in ('owners','relations'):
                    diff = changes(a[k],b[k])
                    ns[k+str(n)] = len(diff)
                    ns[k+str(n)+'Cases'] = int(bool(diff))
                    for item in diff:
                        details.append([path.stem,mode,3*n,k,item,a[k].get(item,'-'),b[k].get(item,'-')])
                ns['differentRng'+str(n)] = int(a['draws']!=b['draws'])
            movers = []
            for f,a in start.items():
                c,b = test[f],end[f]
                for k in [*metrics,'affected','troops']:
                    assert number(a,k)==number(b,k),(key,f,k)
                ns['reserves'] += a['reserves'] != c['reserves']
                ns['affected'] += bool(a['affected'])
                ns['people'] += len(a['affected'])
                ns['factions'] += 1
                for k in opening:
                    ns[k] += a[k]!=b[k]
                gov = changes(a['governors'],b['governors'])
                ns['gov'] += len(gov)
                for city in gov:
                    details.append([path.stem,mode,0,'governor',city,
                                    label(a['governors'][city]),label(b['governors'][city])])
                row = [path.stem,mode,f,a['name'],'、'.join(map(label,a['affected'])),
                       difference(a['reserves'],c['reserves']),','.join(gov),
                       *[difference(label(a[k]),label(b[k])) if k in ('civil','military')
                         else difference(a[k],b[k]) for k in opening]]
                checks = []
                for n,(x,y) in enumerate(pairs):
                    old,new = x['factions'][f],y['factions'][f]
                    for k in metrics:
                        row.append(difference(number(old,k),number(new,k)))
                        ns[k+str(n)+'Diff'] += number(old,k)!=number(new,k)
                    if n:
                        flags = [flagged(old,new,k) for k in ('strength','grain')]
                        if old['count']!=new['count']:
                            flags.append('count')
                            if n==2:
                                movers.append(f"{a['name']} {old['count']}→{new['count']}")
                        for flag in filter(None,flags):
                            ns[flag+str(n)] += 1
                        checks.append(','.join(filter(None,flags)) or '-')
                factions.append([*row,*checks])
            scenarios.append([data['title'],mode,*[ns[k] for k in (
                'factions','affected','people','first','reserves','final','gov','civil','military',
                'owners1','owners2','relations1','relations2','strength2','grain2')],
                final[-1]['draws']-base[-1]['draws'],'、'.join(movers) or '-'])
            totals.update(ns)
    follow_up(raw, skipped)
    table('stops.tsv',skipped)
    assert len(skipped)==1 and len(scenarios)==61
    table('scenarios.tsv',scenarios)
    table('balance.tsv',factions)
    table('details.tsv',details)
    (docs/'summary.json').write_text(json.dumps(totals,sort_keys=True,indent=2,ensure_ascii=False)+'\n')
    (docs/'runs.sha256').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p)+'\n'
                                            for p in sorted(raw)))
    saves = [root/'saves'/f'{p.stem}-{mode}.json' for p in cases for mode in ('regional','world')]
    (docs/'states.sha256').write_text(''.join(saved_digest(p)+'  '+p.name+'\n' for p in sorted(saves)))
    print(dict(totals))


if __name__=='__main__':
    run()
