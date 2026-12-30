"""Compare the generated campaign to the shipped 5.03, not the input to the GIS compiler."""
from pathlib import Path
import json
import subprocess
import cv2
import numpy as np
from shapely.geometry import LineString

root=Path('build/m50w')
ref='d4881a4e5258870d9b72866eed3b0448e25b4834'
def unpack(b):
    return json.loads(b.split(b'GameGISData=')[1].strip()[:-1])

old=unpack(subprocess.check_output(['git','show',ref+':game/map-gis-data.js']))
new=unpack((root/'map-gis-data.js').read_bytes())
assert old.keys()==new.keys()
assert [k for k in old if old[k]!=new[k]]==['roads']
changes=[]
for i,(a,b) in enumerate(zip(old['roads'],new['roads'],strict=True)):
    if a==b:
        continue
    assert a[:2]==b[:2] and a[3]==b[3]
    def line(r):
        return LineString([p for _,part in r[2] for p in part])
    def spans(r):
        return [LineString(part).length for wet,part in r[2] if wet]
    prev,curr=spans(a),spans(b)
    if i==483:
        assert len(prev)==2 and not curr
        assert b[:2]==['hanzhong','jingzhao']
        assert b[2][0][1][:33]==new['roads'][74][2][0][1][:33]
        assert a[2][-1][1][3:]==b[2][0][1][112:]
    else:
        assert line(a).hausdorff_distance(line(b))<1e-6
        assert len(curr)==len(prev) and sum(curr)<sum(prev)
    changes.append(i)
    print(i,*a[:2],*[','.join('%.3f'%x for x in xs) or 'dry' for xs in (prev,curr)])
assert changes==[116,170,174,483]
# Reconstruct the universal land centre lines independently. No historic
# seats, ports or out-of-scenario paths should be baked into the shoulders.
mask=np.zeros((14400,14976),'u1')
def mark(p):
    cv2.polylines(mask,[(np.asarray(p)*8).astype('i4')],False,1,1)
fixed=set.intersection(*(set(d['roads']) for d in new['dates'].values()))
fixed={i for i in fixed if not new['roads'][i][3]}
assert len(fixed)==241
for i in fixed:
    for wet,p in new['roads'][i][2]:
        if not wet:
            mark(p)
for _,_,links in new['ferries']:
    for p in links:
        mark(p)
margin=np.memmap(root/'verge.raw','u1','r',shape=mask.shape)
for y in range(0,len(mask),600):
    assert np.array_equal(margin[y:y+600]==0,mask[y:y+600]!=0)
print('All 30 calendars, other 565 roads, ferry links, shipping and 241 fixed road beds verified')
