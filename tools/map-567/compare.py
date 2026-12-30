"""Paired comparisons by opening and owner. No missing observations permitted."""
import csv
import sys
from collections import defaultdict
from pathlib import Path

root = Path('docs/verification/map-567')
def read(name):
    with (root/(name+'.tsv')).open() as f:
        rows = list(csv.reader(f, delimiter='\t'))[1:]
    result = {tuple(row[:6]):sum(map(int,row[6:])) for row in rows}
    assert len(result) == len(rows) and len({k[0] for k in result}) == 30
    return result

out = Path(sys.argv[1]) if len(sys.argv)>1 else root
names = ['control', 'natural', 'fields', 'private', 'policies', 'limited']
values = [read(n) for n in names]
for stage in ('fields','policies'):
    prior = read('before-share-'+stage)
    current = values[names.index(stage)]
    assert prior.keys() == current.keys()
    print('compared before sharing', stage, 'unmatched', len(prior.keys() ^ current.keys()))
    assert all(current[row] <= prior[row] for row in current)
assert all(values[3][row] <= values[2][row] for row in values[2])
assert all(values[5][row] <= values[4][row] for row in values[4])
print('cities affected by draft capacity',sum(values[5][row] != values[4][row] for row in values[4]))
baseline = read('before-regions-limited')
assert baseline.keys()==values[-1].keys()
affected = [values[-1][row]-n for row,n in baseline.items()]
print('regional supply changes (gain/equal/loss)',sum(n>0 for n in affected),
      affected.count(0),sum(n<0 for n in affected))
groups = defaultdict(lambda:[0]*len(names))
for name, data in zip(names, values):
    unmatched = data.keys() ^ values[0].keys()
    print(name, len(data), 'unmatched',len(unmatched))
    assert not unmatched, sorted(unmatched)[:3]
for row in values[0]:
    date, city, owner = row[:3]
    for group in (owner,'*'):
        for i, data in enumerate(values):
            groups[date,group][i] += data[row]
for whole in (True,False):
    with (out/('openings.tsv' if whole else 'factions.tsv')).open('w') as f:
        print('date','faction',*names,*[n+'_delta_percent' for n in names[1:]],sep='\t',file=f)
        results = []
        for (date,owner), data in sorted(groups.items()):
            if (owner=='*') != whole:
                continue
            delta = [round((g-data[0])*100/data[0],4) if data[0] else 0 for g in data[1:]]
            print(date,owner,*data,*delta,sep='\t',file=f)
            results.append(delta)
        print('opening' if whole else 'faction',len(results),[(min(s),max(s)) for s in zip(*results)])
        if whole:
            assert all(abs(r[0]) <= 2 and max(r)<=5 for r in results)
