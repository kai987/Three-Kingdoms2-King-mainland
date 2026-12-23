"""Check port connections from the frozen registry and exported geometry."""
import gzip
import json
from pathlib import Path
import numpy as np
from shapely import LineString, get_coordinates, line_interpolate_point, distance, union_all

def read(path):
    return json.loads(Path(path).read_text())

def samples(line):
    return line_interpolate_point(line,np.arange(.001,line.length-.00001,.005))

positions={cid:list(map(float,loc.split()))[:2] for cid,loc,_ in
           read('docs/verification/map-401/after.json')['regular']['points']}
registry=json.loads(Path('game/map-harbour-data.js').read_text().split('=',1)[1].strip().rstrip(';'))
for key,n,m in [('han',4,7),('d22',15,49)]:
    base=Path('build/m413/public')
    out=Path('build/m414/public')
    old=read(base/(key+'.json'))
    d=read(out/(key+'.json'))
    assert len(d['routes'])==m and d['routes']==old['routes']
    assert d['holds']==old['holds'] and all(d['towns'][k]==t for k,t in old['towns'].items())
    assert all(t['xy']==positions[c] for c,t in d['towns'].items())
    if key=='han':
        expected={p:next(iter(v.values()))[-1] for p,v in registry['roads'].items()
                  if p.split('@')[0] in old['towns'] and isinstance(v,dict)}
        wet=np.fromfile('build/m413/han.raw','u1').reshape(-1,1248)
        ocean=np.zeros_like(wet)
    else:
        expected={p['id']:p['path'][-1] for p in old['ports']}
        wet=np.vstack([np.fromfile(f,'u1').reshape(-1,1248)
                       for f in ('build/m414/north.raw','build/m412/wet.raw')])
        ocean=np.pad(np.fromfile('build/m412/sea.raw','u1').reshape(-1,1248),((240,0),(0,0)))
    assert gzip.decompress((out/(key+'.bin')).read_bytes()).endswith(wet.tobytes())
    assert len(d['ports'])==len(expected)==n and {r['id'] for r in d['ports']}==expected.keys()
    def cells(points):
        x,y=np.floor((get_coordinates(points)-d['origin'])*8).astype(int).T
        assert min(x.min(),y.min())>=0 and max(x)<1248 and max(y)<len(wet)
        return y,x
    features=read(out/(key+'.geojson'))['features']
    records={}
    for tag in ['port_road','port','pier']:
        fs=[f for f in features if f['properties']['kind']==tag]
        records[tag]={f['properties']['id']:f for f in fs}
        assert len(fs)==n and records[tag].keys()==expected.keys()
    assert [f for f in features if f['properties']['kind'] in ('road','bridge','ferry')]==[
        f for f in read(base/(key+'.geojson'))['features'] if f['properties']['kind'] in ('road','bridge','ferry')]
    shared=total=km=reuse=sea=0
    links=[]
    for r in d['ports']:
        pid=r['id']
        city=pid.split('@')[0]
        assert (r['from'],r['to'])==(city,pid)
        sea+=r['kind']=='sea'
        road=r['points'][:len(r['points'])-len(r['pier'])+1]
        assert road[-1]==r['landing']==r['pier'][0] and road[:-1]+r['pier']==r['points']
        np.testing.assert_allclose([road[0],r['pier'][-1]],[positions[city],expected[pid]],rtol=0,atol=.001)
        for tag,coords in [('port',expected[pid]),('pier',r['pier']),('port_road',road)]:
            xy=(np.asarray(records[tag][pid]['geometry']['coordinates'])-[72,50])*[26,-30]
            np.testing.assert_allclose(xy,coords,rtol=0,atol=.00001)
        assert r['km']==r['landKm']>0 and len(r['profile'])==120
        km+=r['km']
        trace=LineString(road)
        assert trace.is_simple,pid
        s=samples(trace)
        ij=cells(s)
        total+=len(s)
        assert not ocean[ij].any()
        assert wet[cells(samples(LineString(r['pier'])))].all()
        if r['shared']:
            prefix=r['shared']
            assert prefix==road[:len(prefix)]
            assert any(prefix==line[:len(prefix)] for t in old['routes']
                       for line in (t['points'],t['points'][::-1]))
            shared+=1
            reuse+=r['sharedKm']
        spans=[]
        for c in r['crossings']:
            line=LineString(c['points'])
            assert line.difference(trace.buffer(.0001)).is_empty
            assert wet[cells(samples(line))].all()
            assert any(b['kind']==c['kind']=='bridge' and
                       LineString(b['points']).hausdorff_distance(line)<.00001
                       for t in old['routes'] if t['id']==c['road'] for b in t['crossings'])
            spans.append(line)
            links.append((city,c['road']))
        hit=wet[ij]>0
        if hit.any():
            assert spans and np.all(distance(s[hit],union_all(spans))<.0001),pid
    assert links==([] if key=='han' else [('jinan','jinan:pingyuan:land'),('hejian','hejian:bohai:land')])
    print(key,'roads unchanged',m,'ports',n,'sea ports',sea,'samples',total,'km',round(km,1),
          'shared',shared,round(reuse,1),'unmatched 0 sea road 0 unmarked crossings 0 bridges',links)
