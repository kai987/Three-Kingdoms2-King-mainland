"""Recompute paired totals and named examples without using the game implementation."""
from collections import Counter
import json
from pathlib import Path
import sys

root = Path(sys.argv[1]) if len(sys.argv)>1 else Path('build/kin50')


def read(stem):
    samples = {}
    for line in (root / (stem+'.jsonl')).read_text().splitlines():
        row = json.loads(line)
        key = row['name'],row['full']
        assert key not in samples
        samples[key]=row
    return samples


old,new = read('before'),read('after')
unmatched = sorted(old.keys() ^ new.keys())
assert not unmatched and len(old)==60,unmatched
cases = {
    '190-01': {'987-736':86},
    '191-10': {'987-736':25,'35-32':25},
    '196-06': {'521-ding':80,'37-34':88},
    '198-03': {'521-ding':5},
    '202-06': {'37-34':18,'37-29':45,'29-34':88,'521-526':95,'521-816':80},
    '207-09': {'526-516':88,'929-946':35},
    '215-08': {'526-516':38},
    '219-07': {'521-501':90,'526-516':22},
    '221-07': {'526-516':12},
    '249-01': {'542-571':10,'582-580':20},
}
totals,counts,missing=Counter(),Counter(),Counter()
for key,row in new.items():
    for k in ('fiction','officers','couples','draws'):
        assert old[key][k]==row[k],(key,k)
    for k,v in cases.get(key[0],{}).items():
        assert row['bonds'][k]==v,(key,k,row['bonds'][k])
    assert row['turn']==4
    if row['fiction']:
        assert not row['exceptions']
    missing.update(k for k,v in row['bonds'].items() if v is None)
    counts.update(row['checked'])
    totals.update(before=old[key]['edges'],after=row['edges'],couples=row['couples'],
                  people=row['officers'],exceptions=len(row['exceptions']),fiction=int(row['fiction']))
print(json.dumps(dict(paired=len(new),unmatched=unmatched,totals=totals,
                      by_rule=counts,absent_samples=missing),sort_keys=True,indent=2))
