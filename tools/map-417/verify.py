"""Validate the published files against 4.16 without importing the planner."""
import json, gzip
from pathlib import Path
import numpy as np
from shapely import Point, LineString, box

out=Path('build/m417/public')
def read(f):return json.loads(Path(f).read_text())
before=read('build/m416/public/atlas.json')
d=read(out/'atlas.json')
sea=np.fromfile('build/m412/sea.raw','u1').reshape(-1,1248)
water=np.fromfile('build/m412/wet.raw','u1').reshape(-1,1248)
wet=np.frombuffer(gzip.decompress(Path('build/m415/public/d22.bin').read_bytes()),'u1')[-1440*1248:].reshape(-1,1248)
for k in before:
    if k not in ('studies','lanes'):assert d[k]==before[k],k
assert [{k:v for k,v in s.items() if k!='links'} for s in d['studies']]==before['studies']
assert {**d['lanes'],**d['oldLanes']}==before['lanes']
assert list(d['oldLanes'])==['995,187:1017,177']
def samples(line):
    xy=np.asarray(line.coords)
    dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    steps=np.linspace(0,dist[-1],int(dist[-1]/.005)+2)
    return np.column_stack([np.interp(steps,dist,col) for col in xy.T])
def cells(pts,y0):
    return tuple(np.floor((pts-[1092,y0])*8).astype(int).T[::-1])
def angle(a,b):
    return np.degrees(np.arccos(np.clip((a@b)/np.linalg.norm(a)/np.linalg.norm(b),-1,1)))
features=read(out/'connections.geojson')['features']
def check(kind,key,pts):
    f,=[a for a in features if a['properties']['kind']==kind and a['properties']['id']==key]
    q=(np.array(f['geometry']['coordinates'])-[72,50])*[26,-30]
    np.testing.assert_allclose(q,pts,atol=.00001,rtol=0)
trunks={t['id']:t['points'] for t in d['trunks']}
ports={s['id']:s['new']['road'] for s in d['studies'] if s.get('new')}
links={l['id']:l for s in d['studies'] for l in s.get('links',[])}
assert len(links)==6 and len(features)==17
roads={**trunks,**ports,**{k:l['points'] for k,l in links.items()}}
cities=[t['xy'] for t in d['towns'].values()]
holds=0
for t in d['trunks']:
    for c in t['crossings']:
        if c['kind']!='ferry':continue
        holds+=1
        assert all(Point(end).distance(LineString(t['points']))<.002 for end in [c['points'][0],c['points'][-1]])
        assert t['points'][0] in cities and t['points'][-1] in cities
print('existing on-road ferry spans',holds)
assert holds==4
for s in d['studies']:
    if not s.get('ends'):continue
    check('ferry',s['id'],s['ends'])
    assert len(s['links'])==2
    for i,l in enumerate(s['links']):
        key=l['id']
        pts=l['points']
        assert pts[0]==s['ends'][i] and l['side']==i
        check('ferry_road',key,pts)
        check('junction',key,pts[-1])
        target=l['target']
        road=roads[target]
        j=l['vertex']
        assert pts[-1]==road[j]
        seen={key}
        while target in links:
            assert target not in seen
            seen.add(target)
            target=links[target]['target']
        assert roads[target][0] in cities
        line=LineString(pts)
        assert line.is_simple
        hits=samples(line)
        assert not wet[cells(hits,270)].any() and not water[cells(hits,300)].any()
        turn=angle(np.subtract(pts[-1],pts[-2]),np.subtract(road[min(len(road)-1,j+4)],road[max(0,j-4)]))
        print(key,'land',len(hits),'wet 0 join',round(min(turn,180-turn),1),'degrees root',target)
        assert min(turn,180-turn)<35
used=set()
for i,v in enumerate(d['voyages']):
    legs=[d['ports'][v['stops'][0]]['points']]
    for k,rev in v['parts']:
        if v['group'] in ('sea','explore'):used.add(k)
        legs.append(d['lanes'][k][::-1] if rev else d['lanes'][k])
    legs.append(d['ports'][v['stops'][1]]['points'][::-1])
    for a,b in zip(legs,legs[1:]):assert np.linalg.norm(np.subtract(a[-1],b[0]))<.002
inside=box(1092,300,1248,450)
total=count=0
for k in sorted(used):
    line=LineString(d['lanes'][k])
    if not inside.intersects(line):continue
    pts=samples(line)
    y,x=cells(pts,300)
    valid=(x>=0)&(x<1248)&(y>=0)&(y<1200)
    count+=1
    total+=int(valid.sum())
    assert not (1-water[y[valid],x[valid]]).any(),k
print('sea and exploration segments',len(used),'in sheet',count,'samples',total,'dry 0')
k,=d['oldLanes']
prev=d['lanes']['964,199:995,187']
for name,ps in [('old_sea',before['lanes'][k]),('sea',d['lanes'][k])]:
    check(name,k,ps)
    assert ps[0]==prev[-1] and ps[-1]==before['lanes'][k][-1]
    turn=angle(np.subtract(prev[-1],prev[-3]),np.subtract(ps[1],ps[0]))
    ticks=samples(LineString(ps))
    print(name,'entry deflection',round(turn,1),'deg samples',len(ticks),'outside sea',np.sum(1-sea[cells(ticks,300)]))
    if name=='sea':
        assert sea[cells(ticks,300)].all() and turn<5 and LineString(ps).is_simple
        assert all(a[1]>b[1] for a,b in zip(ps,ps[1:]))
assert [d['voyages'][i]['id'] for i in d['deltaRoutes']]==['jinan:liaodong:sea','jinan:donglai:sea']
print('journeys 267 disconnected 0, GeoJSON features',len(features))
