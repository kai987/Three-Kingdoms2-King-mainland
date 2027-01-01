"""Independent cell intersections for affected roads, channels and berth."""
import json
from math import ceil, dist, floor
from pathlib import Path
import subprocess
import sys

import rasterio


def cells(points):
    # Split each edge at every horizontal and vertical cell boundary.
    for a,b in zip(points,points[1:]):
        cuts = {0.,1.}
        for x,y in zip(a,b):
            for n in range(floor(min(x,y)*8)+1,ceil(max(x,y)*8)):
                cuts.add((n/8-x)/(y-x))
        ts = sorted(cuts)
        for lo,hi in zip(ts,ts[1:]):
            if dist(a,b)*(hi-lo)>1e-7:
                yield tuple(c+(d-c)*(lo+hi)/2 for c,d in zip(a,b))


def wet(p):
    return int(mask[floor((p[1]+300)*8),floor((p[0]+312)*8)])


def check(points,expected):
    samples = list(cells(points))
    wrong = [p for p in samples if wet(p)!=expected]
    assert not wrong, (len(wrong),wrong[:3])
    return len(samples)


raw = json.loads(Path('game/map-gis-data.js').read_text().split('=',1)[1].strip(' ;\n'))
# Compare the archived geometry against its own edition. Also run the
# exact cell and continuity checks on the new fork when requested.
current = '--current' in sys.argv
d = json.loads(subprocess.check_output(['node','tools/bohai66/chart.cjs'] + ([] if current else ['--previous-south'])))
with rasterio.open('docs/verification/map-554/water.tif') as src:
    mask = src.read(1)
    with rasterio.open('docs/verification/river64/rivers.tif') as patch:
        i,j = src.index(*patch.xy(0,0))
        mask[i:i+patch.height,j:j+patch.width] = patch.read(1)

assert raw['dates']==d['dates']
port = 'hejian@879,168'
assert [k for k,row in raw['ports'].items() if row!=d['ports'][k]]==[port]
bank,berth,_ = d['ports'][port]
old = raw['ports'][port][0]
assert raw['ports'][port][1]==berth and wet(berth) and not wet(bank)
assert all(wet((old[0]+x/8,old[1]+y/8)) for x in (-1,0,1) for y in (-1,0,1) if x or y)
assert wet((bank[0],bank[1]-.125)) and not wet((bank[0],bank[1]+.125))
assert d['roads'][375][3]==[bank,berth]
print('port',old,'=>',bank,'berth',berth,'max bank offset 0.125')
for n in (32,37,142,181,322,375):
    a,b,p,pier = d['roads'][n]
    original = raw['roads'][n][2]
    assert original[0][1][0]==p[0][1][0]
    assert p[-1][1][-1]==(bank if pier else original[-1][1][-1])
    for j,(water,ps) in enumerate(p):
        assert water==j%2 and len(ps)>1 and (not j or p[j-1][1][-1]==ps[0])
    print(n,a,b,'cell intervals',sum(check(ps,w) for w,ps in p),'wet spans',sum(w for w,_ in p))
for epoch,info in d['dates'].items():
    for a,b in ((32,322 if epoch=='27911' else 181),(37,142)):
        assert {a,b}<=set(info['roads'])
        assert d['roads'][a][2][-2][1]==d['roads'][b][2][1][1][::-1]
    assert 375 in info['roads']
print('Shared ferries verified',len(d['dates']),'dates')
for k in ('941,165:956,135','956,135:993,155','sea425:993,155:west','941,165:992,184','sea425:992,184:west'):
    print(k,'wet intervals',check(d['paths'][k][1],1))
for before,after in zip(raw['voyages'],d['voyages'],strict=True):
    assert {**before,'parts':after['parts']}==after
    if before==after:
        continue
    chain = [d['paths'][k][1][::-1 if rev else 1] for k,rev in after['parts']]
    assert all(dist(p[-1],q[0])<=.001 for p,q in zip(chain,chain[1:]))
    assert [chain[0][0],chain[-1][-1]]==[d['ports'][k][1] for k in after['stops']]
    print('continuous',after['id'])

# Persist the measured chart in geographic coordinates for independent review.
features = []
def feature(name,kind,points,**kwargs):
    line = [[round(x/26+72,8),round(50-y/30,8)] for x,y in points]
    features.append(dict(type='Feature',properties=dict(name=name,kind=kind,**kwargs),
                         geometry=(dict(type='Point',coordinates=line[0]) if len(line)==1
                                   else dict(type='LineString',coordinates=line))))

for i in (32,37,142,181,322,375):
    a,b,parts,pier = d['roads'][i]
    dates = [k for k,v in d['dates'].items() if i in v['roads']]
    for idx,(w,ps) in enumerate(parts):
        feature(a+'–'+b,'crossing' if w else 'dry',ps,road=i,part=idx,dates=dates)
feature(port,'landing',[bank])
feature(port,'pier',[bank,berth])
for k in ('941,165:992,184','sea425:992,184:west'):
    mode,ps,_ = d['paths'][k]
    feature(k,mode,ps,services=[v['id'] for v in d['voyages'] if any(t==k for t,r in v['parts'])])
payload=json.dumps(dict(type='FeatureCollection',features=features),separators=(',',':'),ensure_ascii=False)+'\n'
target=Path('docs/verification/bohai66/transport.geojson')
if current:
    live = json.loads(Path('docs/verification/bohai73/transport.geojson').read_bytes())
    for feature, entry in zip(features[-2:],live['features'][1:],strict=True):
        assert feature['properties']['name'] == entry['properties']['section']
        assert all(dist(a,b)<1e-8 for a,b in zip(feature['geometry']['coordinates'],
                   entry['geometry']['coordinates'],strict=True))
elif '--write' in sys.argv:
    target.write_text(payload)
else:
    assert target.read_text()==payload
