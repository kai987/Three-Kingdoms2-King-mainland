"""Independently tally the stored city pairs, calendar counts and save traces."""
from collections import Counter
import json
from pathlib import Path

root = Path(__file__).resolve().parent


def rows(name):
    return [json.loads(s) for s in (root/(name+'.jsonl')).read_text().splitlines()]


data = rows('sample')
months = {(r['seed'], r['month']): r['counts'] for r in data if 'counts' in r}
assert len(months) == 32*12
for hazard in ('flood', 'drought'):
    monthly = [sum(count for seed in range(1, 33)
                   for kind, count in months[seed, m].items() if kind.startswith(hazard))
               for m in range(1, 13)]
    assert min(monthly) > 0
    print(hazard, *monthly, 'total', sum(monthly))

paired = [r for r in data if 'typhoon' in r]
assert len({(r['seed'], r['turn'], r['city']) for r in paired}) == len(paired)
assert all(not r['baseline'] or r['linked'] for r in paired)
for level in (1, 2, 3, 0):
    group = [r for r in paired if not level or r['typhoon'] == level]
    rates = dict(total=len(group), baseline=sum(bool(r['baseline']) for r in group),
                 linked=sum(bool(r['linked']) for r in group))
    print(level or 'all', rates, 'gain (pp)', round(100*(rates['linked']-rates['baseline'])/len(group), 2))
assert data[-1] == dict(pairs=rates, unmatched=0)
assert (rates['linked']-rates['baseline'])*5 >= len(paired)

baseline = rows('base')
for name in ('before-order-fix', 'candidate'):
    other = rows(name)
    assert len(other) == len(baseline) == 31
    mismatches = Counter(r['version'] for r,s in zip(baseline, other) if r != s)
    print(name, 'mismatches by version', dict(mismatches))
    if name == 'candidate':
        assert not mismatches
