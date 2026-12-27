"""Verify the raw paired turn records. Wall time is descriptive only."""
import csv
import statistics
import sys
from pathlib import Path

base = Path('docs/verification/map-567')
dates = {row['date'] for row in csv.DictReader((base/'openings.tsv').open(),delimiter='\t')}


def read(path, modes=(3,4)):
    with path.open() as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    samples = {(r.pop('date'),int(r.pop('mode')),int(r.pop('turn'))):
               {key:int(value) for key,value in r.items()} for r in rows}
    expected = {(d,m,t) for d in dates for m in modes for t in (1,2,3)}
    assert len(rows) == len(samples) == 3*len(dates)*len(modes) and samples.keys() == expected, expected ^ samples.keys()
    return samples


original = read(base/'observations.tsv')
saved = read(base/'before-replay-observations.tsv')
edits = [(k,metric,row[metric]-saved[k][metric]) for k,row in original.items()
         for metric in row if metric!='ms' and row[metric]!=saved[k][metric]]
assert sorted(edits)==[((d,4,3),'grain',2) for d in ('225-07','249-01')], edits
before = read(base/'before-duty.tsv')
soldiers = read(base/'before-share-observations.tsv')
for k, previous in before.items():
    if k[1] == 3:
        assert all(soldiers[k][f] == n for f,n in previous.items() if f != 'ms'), k
for metric in ('grain','owners','cities','draws','troops','reserves','projects'):
    delta = [soldiers[d,4,3][metric]-before[d,4,3][metric] for d in dates]
    print('revised military', metric, min(delta), max(delta), 'unchanged', delta.count(0))
for m in (3, 4):
    for metric in ('grain','owners','cities','draws','troops','reserves','projects'):
        delta = [original[d,m,3][metric]-soldiers[d,m,3][metric] for d in dates]
        print('revised shares', m, metric, min(delta), max(delta), 'unchanged', delta.count(0))
if sys.argv[1:]:
    repeat = read(Path(sys.argv[1]))
    for key, row in original.items():
        assert all(n == repeat[key][k] for k,n in row.items() if k != 'ms'), key

for m in (3,4):
    all_rows = [v for (d,mode,t),v in original.items() if mode == m]
    ends = [original[d,m,3] for d in dates]
    print('military, front, total spirit', *[sum(r[k] for r in ends) for k in ('military','front','military_spirit')])
    print(m, 'median ms', statistics.median(r['ms'] for r in all_rows),
          'peak convoys', max(r['convoys'] for r in all_rows), 'peak empty',max(r['empty'] for r in all_rows),
          'end projects',sum(r['projects'] for r in ends), 'with projects',sum(r['projects']>0 for r in ends))
for metric in ('grain','owners','cities','draws','troops','reserves'):
    pairs = [(original[d,3,3][metric],original[d,4,3][metric]) for d in dates]
    delta = [b-a for a,b in pairs]
    print(metric, min(delta),max(delta), 'matched values',delta.count(0))
    if metric == 'grain':
        relative = [(b-a)*100/a for a,b in pairs]
        print('grain change %', min(relative),max(relative))
