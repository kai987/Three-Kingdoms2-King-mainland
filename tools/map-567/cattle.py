"""Compare only the cattle toggle, holding the same opening, seed and AI rules."""
import csv
from pathlib import Path
import statistics
import sys

root = Path('docs/verification/map-567')


def sample(path, mode):
    with path.open() as stream:
        data = [row for row in csv.DictReader(stream, delimiter='\t') if int(row['mode'])==mode]
    out = {(row.pop('date'), int(row.pop('turn'))):{k:int(v) for k,v in row.items()} for row in data}
    assert len(out)==len(data)==90
    return out


prior = sample(root/'observations.tsv',4)
cattle = sample(root/'oxen.tsv',5)
earlier = sample(root/'before-regions-oxen.tsv',5)
before = sample(root/'before-trade-oxen.tsv',5)
assert cattle.keys()==prior.keys()==earlier.keys()==before.keys()
for k,row in cattle.items():
    assert row['bought'] == row['sold'] >= 0 and row['gold'] >= 0, k
if sys.argv[1:]:
    replay = sample(Path(sys.argv[1]),5)
    assert replay.keys()==cattle.keys()
    for k,row in cattle.items():
        assert all(row[f]==replay[k][f] for f in row if f!='ms'), k
ends = [k for k in sorted(cattle) if k[1]==3]
assert len(ends)==30
for field in ('grain','owners','cities','draws','troops','reserves','projects','military','front'):
    change = [cattle[k][field]-prior[k][field] for k in ends]
    print('capacity', field, min(change),max(change), 'unchanged',change.count(0))
for k in ends:
    assert abs(cattle[k]['grain']-prior[k]['grain'])*100 <= prior[k]['grain'],k
for k in ends:
    assert abs(cattle[k]['grain']-earlier[k]['grain'])*100 <= earlier[k]['grain'], k
for field in ('grain','owners','cities','draws','troops','reserves','projects','military','front'):
    change = [cattle[k][field]-earlier[k][field] for k in ends]
    print('regional', field, min(change),max(change), 'unchanged',change.count(0))
for k in ends:
    assert abs(cattle[k]['grain']-before[k]['grain'])*100 <= before[k]['grain'], k
changed = [k for k,row in before.items() if any(row[f]!=cattle[k][f] for f in row if f!='ms')]
print('trade changed rows',len(changed),'bought',sum(cattle[k]['bought'] for k in ends))
print('official/private/unfilled',*(sum(cattle[k][f] for k in ends) for f in ('official','private','unfilled')))
print('median ms',statistics.median(r['ms'] for r in cattle.values()),
      'peak empty',max(r['empty'] for r in cattle.values()),'peak convoys',max(r['convoys'] for r in cattle.values()))
