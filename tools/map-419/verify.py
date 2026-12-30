"""Read-only audit from frozen roads, the 4.15 mask and the published exports."""
import json,gzip
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from shapely import LineString,Point

def read(k,file='atlas.json'):
    return json.loads(Path('build/m'+str(k)+'/public/'+file).read_text())
a,d=read(418),read(419)
for k in a.keys()-{'trunks','sources'}:assert d[k]==a[k],k
for k,ref in a['sources'].items():assert d['sources'][k]==ref
assert a['trunks'][:7]==d['trunks'][:7]
old={r['id']:r for r in a['trunks'][7:]}
roads={r['id']:r for r in d['trunks'][7:]}
assert old.keys()==roads.keys() and len(roads)==63
assert len({v[k] for v in roads.values() for k in ('from','to')})==33
original=[(key,c['points']) for key,t in old.items() for c in t['crossings'] if c['kind']=='pending']
assert len(original)==48 and len(d['reviews'])==31
sites={s['id']:s for s in d['studies']}
nodes={s['id']:s for s in d['reviews']}
seen={}
for k,s in nodes.items():
    assert s['refs'] and all(d['sources'][v]['url'].startswith('https://') for v in s['refs'])
    assert s['location']=='低' and s['action'] and s['reason']
    for m in s['members']:
        i=m['number']
        assert original[i-1]==(m['road'],m['original']) and i not in seen
        seen[i]=k
        found=[c['points'] for c in roads[m['road']]['crossings'] if c.get('review')==k]
        assert len(found)==1 and found[0] in (s['points'],s['points'][::-1])
assert sorted(seen)==list(range(1,49))
assert len({seen[i] for i in [2,17,18]})==1
print('48/48 traceable, 31 unique, historical evidence',dict(Counter(s['evidence'] for s in nodes.values())))
print('unconfirmed exact coordinates',sum(s['location']=='低' for s in nodes.values()))
wet=np.frombuffer(gzip.decompress(Path('build/m415/public/d22.bin').read_bytes()),'u1')[-1440*1248:].reshape(-1,1248)
sea=np.fromfile('build/m412/sea.raw','u1').reshape(-1,1248)
def edge(p,q):return tuple(sorted((tuple(p),tuple(q))))
expected=defaultdict(set)
samples=changed=0
for key,r in roads.items():
    prior=old[key]
    for k in ('from','to','since','until','via'):assert r.get(k)==prior.get(k)
    ps=r['points']
    assert ps[0]==d['towns'][r['from']]['xy'] and ps[-1]==d['towns'][r['to']]['xy']
    assert prior['points']==r.get('baseline',ps)
    changed+=ps!=prior['points']
    assert len(prior['crossings'])==len(r['crossings'])
    line=LineString(ps)
    assert line.is_simple,key
    for p,q in zip(ps,ps[1:]):
        assert p!=q
        expected[edge(p,q)].add(key)
    xy=np.array(ps)
    dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    q=np.arange(.00053,dist[-1],.0037)
    x,y=[np.floor((np.interp(q,dist,v)-o)*8).astype(int) for v,o in zip(xy.T,[1092,270])]
    assert min(x)>=0 and min(y)>=0 and max(x)<1248 and max(y)<1440
    assert not sea[y[y>=240]-240,x[y>=240]].any(),key
    cover=np.zeros_like(q,bool)
    for c,prev in zip(r['crossings'],prior['crossings']):
        assert c['kind']==prev['kind']!='bridge'
        if prev['kind']!='pending':assert c==prev
        points=c['points']
        assert line.buffer(.00001).covers(LineString(points)),key
        lo,hi=[line.project(Point(p)) for p in [points[0],points[-1]]]
        assert lo<hi
        cover|=(q>=lo)&(q<=hi)
    assert np.array_equal(wet[y,x],cover),key
    samples+=len(q)
    if 'accessSite' in r:
        port=sites[r['accessSite']]['new']
        approach=port['road']+port['pier'][1:]
        assert approach in (ps[:len(approach)],ps[::-1][:len(approach)])
        assert any(port['pier'][-1] in c['points'] for c in r['crossings'])
assert changed==10
assert {r['accessSite'] for r in roads.values() if 'accessSite' in r}=={'qinghe-west','bohai','lu','yan'}
for key in ['hejian:bohai:land','hejian:zhangwu:land']:
    assert roads[key]['points'][:36]==sites['hejian']['new']['road'][:36]
print('33 towns 63 roads, changed',changed,'offshore 0 unmarked water 0 samples',samples)
actual={}
for s in d['segments']:
    assert s['later']==all('since' in roads[k] for k in s['roads'])
    for p,q in zip(s['points'],s['points'][1:]):
        e=edge(p,q)
        assert e not in actual
        actual[e]=set(s['roads'])
assert actual==expected
print('unique edges',len(actual),'shared edges',sum(len(v)>1 for v in actual.values()),'duplicates 0')
fs=read(419,'survey419.geojson')['features']
shared=[s for s in d['segments'] if len(s['roads'])>1]
population=Counter(f['properties']['kind'] for f in fs)
assert population==dict(road=63,review=31,shared=len(shared),ferry=2,proposed=2)
for f in fs:
    props=f['properties']
    tag=props['kind']
    if tag=='review':
        r=nodes[props['id']]
        assert props['sources']==[d['sources'][v]['url'] for v in r['refs']]
        assert props['occurrences']==[m['number'] for m in r['members']]
    elif tag=='shared':
        r=shared.pop(0)
        assert r['roads']==props['roads']
    else:
        r=roads[props['road']]
        if tag!='road':r=next(c for c in r['crossings'] if c['kind']==tag)
    np.testing.assert_allclose((np.array(f['geometry']['coordinates'])-[72,50])*[26,-30],r['points'],atol=.00001,rtol=0)
print('GeoJSON',dict(population),'voyages unchanged',len(d['voyages']))
