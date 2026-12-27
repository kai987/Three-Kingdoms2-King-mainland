"""Recalculate the acceptance totals without importing the game or using the network."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

archive = Path('docs/verification/family-ages')
root = Path(sys.argv[1]) if len(sys.argv)>1 else archive
plan = json.loads((archive/'plan.json').read_text())
checks = plan['criteria']
rows = list(map(json.loads,(root/'results.jsonl').read_text().splitlines()))
births = {int(k):v for k,v in rows.pop()['deliveries'].items()}
pool = rows.pop()
expected = Counter(product(plan['scenarios'],plan['seeds']))
actual = Counter((r['scenario'], r['seed']) for r in rows)
assert expected == actual, (expected-actual,actual-expected)
assert all(r['unchanged'] and not r['mismatch'] and not r['illegal'] and not r['missing'] for r in rows)
offers = [age for r in rows for age in r['offers']]
assert offers and min(offers)>=15 and max(offers)<=20
size = plan['samples']
assert pool['sample']==size
assert all(sum(pool[key].values())==size for key in ('ages','lifetimes','gap'))
assert sorted(map(int,pool['ages']))==list(range(15,21))
assert sorted(map(int,pool['lifetimes']))==list(range(60,106))
average = sum(int(k)*v for k,v in pool['lifetimes'].items())/size
lo, hi = checks['lifespan_mean_range']
assert lo <= average <= hi
near = sum(v for k,v in pool['gap'].items() if int(k)<=2)/size
assert near > .5
total = sum(births.values())
assert total == checks['multiple_samples']
share = (total - births[1])/total
lo,hi = checks['multiple_share_range']
assert lo <= share <= hi
assert births[2] > sum(v for n,v in births.items() if n>2)
for locale in plan['languages']:
    page = json.loads((root/(locale+'.json')).read_text())
    assert 'failure' not in page and page['locale']==locale and len(page['errors'])==checks['browser_errors']
    assert page['overflow']<=1 and len(page['after'])==3
    assert page['ruler'].startswith('53') and all(year in page['library'] for year in ('155','220'))
    assert page['preview'].split(' · ')[0] in page['confirm'] and '120' in page['confirm']
    assert '40' in page['secondary'] and '側室' in page['after'][-1]
    assert 15<=int(page['clerk'][:-1])<=20
    assert page['families'][0].count('2胞胎' if locale=='zh-Hant' else '2つ子')==2
print(json.dumps(dict(openings=len(rows),officers=sum(r['count'] for r in rows),
      offers=len(offers), candidates=sum(r['candidates'] for r in rows), sampled=size,
      lifespan_mean=round(average,4),within_two_years=round(near,6),
      deliveries=total,multiples=total-births[1],multiple_share=share,distribution=births,
      unmatched=[],languages=plan['languages']),ensure_ascii=False,indent=2))
