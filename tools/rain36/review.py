"""Opening stocks and actual payment failures in the two earlier matched runs."""
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys


def panel(root, cases):
    source = Path('docs/verification/relief35')
    hashes = {p: h for h, p in (line.split() for line in (source/'archive.sha256').read_text().splitlines())}
    runs = defaultdict(list)
    for ref in json.loads((source/'deficits.json').read_text()):
        case, seed = ref['case'], ref['seed']
        path = Path(ref['source'])/'budget'/str(seed)/'24'/(case+'.json.gz')
        raw = (root/path).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == hashes[str(source/'archive'/path)]
        run = json.loads(gzip.decompress(raw))
        rows = run['rows']
        assert (case, seed, 181) == (run['case'], run['seed'], len(rows))
        runs[case].append((seed, rows))
    assert set(cases) == set(runs)
    assert all(sorted(s for s, r in v) == [18402, 20810] for v in runs.values())
    return runs


def summary(case, owner, cities, runs, seed):
    def total(field):
        return sum(row[field] for row in cities)
    def meals(c):
        return c['residents'] + c['garrison'] + c['wage_grain']
    gold, grain = total('gold'), total('grain')
    payroll, food = total('wage_gold'), sum(map(meals, cities))
    result = dict(case=case, seed=seed, owner=owner, cities=len(cities), gold=gold, grain=grain,
                  monthly_grain=food, monthly_gold_pay=payroll,
                  grain_months=round(grain/food, 2) if food else None,
                  payroll_months=round(gold/payroll, 2) if payroll else None,
                  grain_under3=sum(c['grain'] < 3*meals(c) for c in cities),
                  pay_under3=sum(c['gold'] < 3*c['wage_gold'] for c in cities),
                  over_capacity=sum(c['grain'] > c['capacity'] for c in cities),
                  grain_review=bool(food and grain >= 24*food),
                  gold_review=bool(payroll and gold >= 60*payroll))
    rows = dict(runs)[seed]
    start = rows[0]['realms'].get(owner, [])
    assert start[:3] == [len(cities), gold, grain], (case, owner, seed, start, result)
    for idx, metric in [(2, 'gold'), (3, 'grain')]:
        result[f'{metric}_gap'] = sum(
            d[idx] for row in rows[1:] for d in row['deficits'].values() if d[0] == owner)
    for step in (36, 180):
        record = rows[step]['realms'].get(owner, [0, 0, 0])
        for k, v in zip(('cities', 'gold', 'grain'), record):
            result[f'{k}_t{step}'] = v
    return result


if __name__ == '__main__':
    inputs = [json.loads((Path(sys.argv[1])/f'opening{seed}.json').read_text()) for seed in (18402,20810)]
    cases = inputs[0]['cases']
    assert set(cases) == set(inputs[1]['cases'])
    runs = panel(Path(sys.argv[2]), cases)
    rows = []
    for opening in inputs:
        seed = opening['options']['seed']
        for case, towns in sorted(opening['cases'].items()):
            groups = defaultdict(list)
            for town in towns.values():
                groups[town['owner']].append(town)
            for owner, cities in sorted(groups.items()):
                if len(cities) >= 10:
                    rows.append(summary(case, owner, cities, runs[case], seed))
    with Path(sys.argv[3]).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print('openings', len(cases), 'matched runs', sum(map(len, runs.values())),
          'large', len(rows), 'cities', sum(x['cities'] for x in rows))
    for col in ('grain_months', 'payroll_months'):
        print(col, 'median', median(x[col] for x in rows if x[col] is not None),
              'missing', sum(x[col] is None for x in rows))
    for col in ('grain_review', 'gold_review', 'grain_under3', 'pay_under3', 'over_capacity'):
        print(col, sum(r[col] for r in rows))
    flagged = [x for x in rows if x['grain_review'] and x['gold_review']]
    print('both', len(flagged))
    for col in ('gold', 'grain'):
        print(col, 'later shortfall', sum(r[f'{col}_gap'] > 0 for r in flagged))

    domestic = [r for r in rows if not r['owner'].startswith('realm_')]
    review = [r for r in domestic if r['grain_review'] and r['gold_review']]
    print('domestic',len(domestic),'both',len(review))
    for col in ('gold','grain'):
        print(col, 'later shortfall', sum(r[f'{col}_gap'] > 0 for r in review),
              'less after year 1', sum(r[f'{col}_t36'] < r[col] for r in review))
    for col in ('grain_months','payroll_months'):
        print('domestic median',col,median(r[col] for r in domestic))
