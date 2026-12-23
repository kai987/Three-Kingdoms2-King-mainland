"""Compare all timings, including both month boundaries and all serialization."""
import json
from pathlib import Path
from statistics import median

root = Path(__file__).parent
def rows(name):
    return [json.loads(line) for line in (root / (name + '.jsonl')).read_text().splitlines()]

before, after = rows('before'), rows('after')
assert len(before) == len(after) == 36
for a, b in zip(before, after):
    assert {k:v for k,v in a.items() if k != 'ns'} == {k:v for k,v in b.items() if k != 'ns'}, (a,b)
    assert a['engine'] == 'rust'
    assert a['date'] == [[208,10,11],[208,10,21],[208,11,1],[208,11,11],[208,11,21],[208,12,1]][a['step']]
print('36/36 paired, 0 unmatched, all views, saves, RNG and dates identical')
def report(name,a,b):
    left,right = median(a)/1e6,median(b)/1e6
    print(f'{name}: {left:.4f} -> {right:.4f} ms ({100*(1-right/left):.2f}% less)')
    return right/left
for tag in ('shi_xie','observer','all'):
    ratio = report(tag,*[[r['ns'] for r in rows if tag in ('all',r['faction'])] for rows in (before,after)])
    if tag != 'shi_xie':
        assert ratio < 1
old,new = rows('map-before'),rows('map-after')
assert old[1]==new[1] and len(old[1])==30
assert report('GIS repeat layer',old[0]['ns'],new[0]['ns']) < .5
