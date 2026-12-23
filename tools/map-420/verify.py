"""Audit the export independently against both surveys and the frozen registry."""
from collections import defaultdict
from pathlib import Path
import gzip,json
import numpy as np
from shapely.geometry import LineString

def read(p):return json.loads(Path(p).read_text())
a=read('build/m419/public/atlas.json')
d=read('build/m420/public/atlas.json')
x=d['xinhe']
lanes=d['lanes']
for key in a.keys()-{'lanes','voyages'}:assert a[key]==d[key]
for k,ps in a['lanes'].items():assert ps==x['original'].get(k,lanes.get(k))
west,middle,east=x['route']
assert middle=='117.2,39.87:118.72,39.7'
assert x['ports']==['yuyang@117.2,39.87','youbeiping@118.72,39.7']
assert lanes[west][-1]==lanes[middle][0]==d['ports'][x['ports'][0]]['position']
assert lanes[east][0]==lanes[middle][-1]==d['ports'][x['ports'][1]]['position']
assert lanes[x['east'][0]]+lanes[x['east'][1]][1:]==a['lanes']['1017,177:1071,157']
assert set(lanes)-set(a['lanes'])=={west,east,x['west'][2],*x['east']}

# Confirm a single coordinate per node and traverse in both directions.
coords={}
graph=defaultdict(set)
local=x['west']+x['route']+x['east']
for k in local:
    u,v=k.split(':')
    for node,p in [(u,lanes[k][0]),(v,lanes[k][-1])]:
        assert coords.setdefault(node,p)==p
    graph[u].add(v)
    graph[v].add(u)
assert graph['943,109']=={'936,84','978,73','956,135','117.2,39.87'}
assert graph['xin-sea']=={'1017,177','1071,157','118.72,39.7'}
for start in graph:
    stack=[start]
    seen=set()
    while stack:
        v=stack.pop()
        if v in seen:continue
        seen.add(v)
        stack.extend(graph[v]-seen)
    assert seen==graph.keys()
print('bidirectional network',len(coords),'nodes',len(local),'legs, junction degrees 4 and 3')
wet=np.frombuffer(gzip.decompress(Path('build/m415/public/d22.bin').read_bytes()),'u1')[-1440*1248:].reshape(-1,1248)
water=np.fromfile('build/m412/wet.raw','u1').reshape(-1,1248)
sea=np.fromfile('build/m412/sea.raw','u1').reshape(-1,1248)
def sample(k):
    xy=np.array(lanes[k])
    assert LineString(xy).is_simple,k
    dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    q=np.linspace(0,dist[-1],int(dist[-1]/.003)+2)
    i,j=[np.floor((np.interp(q,dist,v)-o)*8).astype(int) for v,o in zip(xy.T,[1092,270])]
    assert min(i)>=0 and min(j)>=0 and max(i)<1248 and max(j)<1440
    assert wet[j,i].all(),k
    valid=j>=240
    assert water[j[valid]-240,i[valid]].all(),k
    marine=sea[j[valid]-240,i[valid]]
    if k==east:assert not marine[0] and marine[-1] and np.count_nonzero(np.diff(marine))==1
    if k in [west,middle]:assert not marine.any()
    print(k,len(q),'samples, dry 0, sea transitions',np.count_nonzero(np.diff(marine)))
for k in local:sample(k)
assert LineString(sum((lanes[k] for k in x['route']),[])).is_simple
changed=joins=0
assert len(a['voyages'])==len(d['voyages'])==267
for original,v in zip(a['voyages'],d['voyages']):
    assert {**v,'parts':original['parts']}==original
    changed+=original!=v
    path=[d['ports'][v['stops'][0]]['points']]
    for k,rev in v['parts']:path.append(lanes[k][::-1] if rev else lanes[k])
    path.append(d['ports'][v['stops'][1]]['points'][::-1])
    for legs in [path,[ps[::-1] for ps in path[::-1]]]:
        for p,q in zip(legs,legs[1:]):
            assert np.linalg.norm(np.subtract(p[-1],q[0]))<.002,v['id']
            joins+=1
assert changed==7
print('unchanged destinations 267 resegmented 7 forward and reverse joins',joins,'gaps 0')
features=read('build/m420/public/xinhe.geojson')['features']
assert len(features)==12
assert {f['properties']['edge'] for f in features if f['geometry']['type']=='LineString'}==set(local)
for f in features:
    p=f['properties']
    pts=lanes[p['edge']] if 'edge' in p else coords[p['node']]
    np.testing.assert_allclose((np.array(f['geometry']['coordinates'])-[72,50])*[26,-30],pts,atol=.000001,rtol=0)
print('GeoJSON 8 lines 4 points, all matched')
