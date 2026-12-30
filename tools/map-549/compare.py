"""Recompute matched campaign changes, keeping city IDs and denominators."""
from hashlib import sha256
from pathlib import Path
import csv
import json
import sys

folder = Path('build/m547')
out = Path('docs/verification/map-549')
cases = '194-06 202-06 208-10 215-08 219-07 234-02'.split()


def table(name, rows):
    with (out/name).open('w') as stream:
        writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
        for row in rows:
            writer.writerow(['-' if value in (None,'') else value for value in row])


def diff(a,b):
    return [key for key in sorted(set(a) | set(b)) if a.get(key)!=b.get(key)]


def without_posts(row):
    return dict(row,factions={i:{k:v for k,v in p.items() if k!='governors'}
                              for i,p in row['factions'].items()})


def governors(row):
    return {i:v for p in row['factions'].values() for i,v in p['governors'].items()}


def total(row,k):
    return sum(f[k] for f in row['factions'].values())


def compare(control):
    summary = [['case','turn','governors','cities_changed','base_troops','trial_troops',
                'base_grain','trial_grain','delta_rng_draws','flags_10pct']]
    changes = [['case','turn','metric','key','before','after']]
    stops = [['case','reason']]
    checked = []
    originals = {Path(p).name:h for line in (out.parent/'map-547'/'runs.sha256').read_text().splitlines()
                 for h,p in [line.split()] if '/final/' in p}
    for stem in cases:
        for mode in ['regional','world']:
            key = f'{stem}-{mode}'
            name = f'{key}-2026.json'
            paths = [folder/label/name for label in (control, 'final-549')]
            if not all(p.is_file() for p in paths):
                stops.append([key,'missing files'])
                continue
            digests = [sha256(p.read_bytes()).hexdigest() for p in paths]
            if originals[name]!=digests[0]:
                stops.append([key,'different control'])
                continue
            checked.extend(f'{h}  {p.parent.name if i else "control-549"}/{name}\n'
                           for i,(h,p) in enumerate(zip(digests,paths)))
            base,test = [json.loads(p.read_text()) for p in paths]
            if len(base)!=3 or len(test)!=3 or without_posts(base[0])!=without_posts(test[0]):
                stops.append([key,'incomplete pair or different initial state'])
                continue
            for turn,a,b in zip((0,3,6),base,test,strict=True):
                if a['date']!=b['date'] or a['turn']!=b['turn'] or a['phase']!=b['phase']:
                    stops.append([key,f'phase or clock at {turn}'])
                    break
                gov1,gov2 = governors(a),governors(b)
                for metric,x,y in [('governor',gov1,gov2),('city',a['owners'],b['owners'])]:
                    for i in diff(x,y):
                        changes.append([key,turn,metric,i,x.get(i),y.get(i)])
                counts = []
                flags = []
                for metric in ('troops','grain'):
                    old,new = total(a,metric),total(b,metric)
                    counts.extend([old,new])
                    if old!=new and 10*abs(new-old)>=old:
                        flags.append(metric)
                summary.append([key,turn,len(diff(gov1,gov2)),len(diff(a['owners'],b['owners'])),
                                *counts,b['draws']-a['draws'],','.join(flags)])
    table('comparison.tsv',summary)
    table('changes.tsv',changes)
    table('stops.tsv',stops)
    (out/'runs.sha256').write_text(''.join(checked))
    assert len(stops)==1 and len(summary)==37,stops
    print('12/12 paired, 36 checkpoints, control SHA matches the approved 5.47 run')


if __name__ == '__main__':
    compare(sys.argv[1])
