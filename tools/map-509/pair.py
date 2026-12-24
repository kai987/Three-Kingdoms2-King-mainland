"""Repeatable comparisons for both archived measurements and a fresh live run."""
import csv, sys
from pathlib import Path

base=Path('docs/verification/map-509')
def load(p):
    with p.open() as stream:
        rows=list(csv.DictReader(stream,delimiter='\t'))
    by_id={(r['opening'],r['range'],r['id'],r['tier']):r for r in rows}
    assert len(by_id)==len(rows)==(195+202)*3
    return by_id

old=load(base/'before.tsv')
first=load(base/'first.tsv')
last=load(Path(sys.argv[1]) if len(sys.argv)>1 else base/'after.tsv')
assert old.keys()==first.keys()==last.keys()
print('matched',len(old),'per device, unpaired',len(old.keys()^last.keys()))
moved=set()
for k,r in last.items():
    xy=lambda row:(float(row['x']),float(row['y']))
    assert xy(old[k])==xy(first[k])
    if xy(r)!=xy(old[k]):
        assert k[2] in ('ito','fumi')
        assert xy(r)==({'ito':(1513.98,497.8),'fumi':(1525.76,496.9)})[k[2]]
        moved.add(k)
    for ref,angle in ((old,5),(first,0),(last,0)):
        row=ref[k]
        assert float(row['delta'])<.001 and row['road']=='1'
        assert abs(float(row['degrees'])-angle)<.001
        assert abs(float(row['width'])-float(row['height']))<.001
assert len(moved)==12
print('display offsets changed',len(moved),'across two dates, three views, two towns')
print('max centre error',max(float(r['delta']) for r in last.values()))
for tier in ['outpost','normal','large','giant']:
    widths=[float(r['width']) for r in last.values() if r['tier']==tier]
    print(tier,len(widths),min(widths),max(widths))
    assert max(widths)-min(widths)<.001
