"""Compare the runtime difference rule with the archived, independent B trials."""
from csv import DictReader
import gzip
import json
from pathlib import Path
from remake.taxation import terms

folder = Path('docs/production-trade/tax-burden')
cities = {(c['date'], c['key']): c for c in json.loads((folder/'openings.json').read_text())}
matched = set()
skipped = 0
with gzip.open(folder/'revision.tsv.gz', 'rt', encoding='utf-8') as handle:
    for row in DictReader(handle, delimiter='\t'):
        if int(row['hidden']):
            skipped += 1
            continue
        key = row['date'], row['key']
        c = cities[key]
        stock = int(row['previous'])
        base = min(c['grain'], c['room'])
        quota, rebate, requested, loan = terms(base, c['area'], c['home'], c['estate'],
                                                int(row['land']), stock, c['room'])
        incoming = base - rebate + loan
        result = quota, rebate, requested, loan, incoming, stock + rebate - loan
        expected = tuple(int(row[f]) for f in 'quota rebate requested loan incoming reserve'.split())
        assert result == expected, (key, result, expected)
        assert base + stock == sum(result[-2:]) and loan*2 <= stock
        matched.add((*key, row['land'], row['history']))
print('cities',len(cities),'matched',len(matched),'excluded hidden-household trials',skipped)
assert len(matched) == len(cities)*8 == 7880 and skipped == 2*len(matched)
