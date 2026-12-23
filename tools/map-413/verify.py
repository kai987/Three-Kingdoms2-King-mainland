"""Verify the exported geometry independently against the game and masks."""
import gzip
import json
from pathlib import Path
import numpy as np
from shapely.geometry import LineString
from shapely import line_interpolate_point, get_coordinates, distance, union_all

build = Path('build/m413')
def read(p):
    return json.loads(Path(p).read_text())
source=read('game/data/campaigns/208-10.json')
control=read('docs/verification/map-401/after.json')['regular']['points']
positions={cid:list(map(float,p.split())) for cid,p,tier in control}
for key,count in [('han',7),('d22',49)]:
    data=read(build/'public'/(key+'.json'))
    town=data['towns']
    ids=set(['wudu','hanzhong','baxi','xicheng','jiameng','zitong'] if key=='han' else
            [t['id'] for t in read('build/m410/public/network.json')['towns']])
    assert ids==town.keys()
    lookup={r['id']:(r['from'],r['to']) for r in source['travel_routes']
            if r['mode']=='land' and {r['from'],r['to']}<=ids}
    assert len(lookup)==count==len(data['routes'])
    assert lookup=={r['id']:(r['from'],r['to']) for r in data['routes']}
    assert ids==set(sum(lookup.values(),()))
    for i in ids:
        assert town[i]['xy']+town[i]['display']==positions[i]
    saved=read(build/'public'/(key+'.geojson'))['features']
    lines={f['properties']['id']:f['geometry']['coordinates'] for f in saved if f['properties']['kind']=='road'}
    assert lines.keys()==lookup.keys()
    wet=np.fromfile(build/('han.raw' if key=='han' else '../m412/wet.raw'),'u1').reshape(-1,1248)
    assert gzip.decompress((build/'public'/(key+'.bin')).read_bytes()).endswith(wet.tobytes())
    sea=np.fromfile('build/m412/sea.raw','u1').reshape(-1,1248) if key=='d22' else np.zeros_like(wet)
    def cells(a):
        x,y=np.floor((a-data['origin'])*8).astype(int).T
        assert min(x.min(),y.min())>=0 and max(x)<1248 and max(y)<len(wet)
        return y,x
    total=decks=ferries=gentler=km=0
    for road in data['routes']:
        a,b=lookup[road['id']]
        path=np.array(road['points'])
        np.testing.assert_allclose(path[[0,-1]],[positions[a][:2],positions[b][:2]],rtol=0,atol=.001)
        np.testing.assert_allclose((np.array(lines[road['id']])-[72,50])*[26,-30],path,rtol=0,atol=.00001)
        assert len(road['profile'])==120 and road['km']>0
        km+=road['km']
        gentler+=road['mean']<road['direct']['mean']
        trace=LineString(path)
        samples=line_interpolate_point(trace,np.arange(.002,trace.length,.01))
        ij=cells(get_coordinates(samples))
        total+=len(samples)
        assert not sea[ij].any()
        markers=[]
        for crossing in road['crossings']:
            span=LineString(crossing['points'])
            assert span.length>.45 and span.difference(trace.buffer(.0001)).is_empty
            interior=line_interpolate_point(span,np.arange(.002,span.length-.001,.01))
            assert wet[cells(get_coordinates(interior))].all()
            markers.append(span)
            decks+=crossing['kind']=='bridge'
            ferries+=crossing['kind']=='ferry'
        hit=wet[ij]>0
        if markers:
            assert np.all(distance(samples[hit],union_all(markers))<.0001),road['id']
        else:
            assert not hit.any(),road['id']
    print(key,'towns',len(ids),'roads',count,'km',round(km,1),'samples',total,'unmatched 0','sea 0',
          'bridge occurrences',decks,'ferry occurrences',ferries,'lower mean slope',gentler)
