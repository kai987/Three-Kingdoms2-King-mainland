"""Recompute matched results from the archived measurements."""
import json
from pathlib import Path
from statistics import median
import re
here=Path(__file__).resolve().parent
def scores(path):
    text=path.read_text()
    return [tuple(map(int,pair)) for pair in re.findall(r'(?:攻方|守方) · 參戰 (\d+) · 損失 (\d+) · 餘 (\d+)',text)]
old=scores(here.parent/'map-531-536'/'static-browser.txt')
new=scores(here/'browser.txt')
assert old==new and len(new)==4
assert all(n-lost==left for n,lost,left in new)
print('desktop and touch results', new)
for path in ('paired-first.txt','542.txt'):
    stats=json.loads((here/path).read_text().splitlines()[1])
    rows=stats['samples']
    assert stats['builds']==1 and len(rows)==3
    a,b=(median(row[key] for row in rows) for key in ('rebuildMs','reuseMs'))
    print(f'{path} · redraw {a:.3f} ms · reuse {b:.3f} ms · median reduction {(1-b/a)*100:.1f}%')
assets=sorted((here.parents[2]/'game/assets/warfield').glob('*.webp'))
assert len(assets)==8
print('runtime art bytes',sum(f.stat().st_size for f in assets))
