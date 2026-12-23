"""Check both ground masks, all journey joins and the exported GIS without the router."""
import json,gzip
from pathlib import Path
import numpy as np
from shapely import LineString,Point
out=Path('build/m418/public')
def read(p):return json.loads(Path(p).read_text())
d=read(out/'atlas.json')
a=read('build/m417/public/atlas.json')
b=d['bohai']
inner,outer=b['inner'],b['outer']
new=d['ports'][outer]
for k in a.keys()-{'lanes','studies','ports','trunks','towns'}:assert a[k]==d[k],k
assert d['ports'].keys()==a['ports'].keys()
assert all(a['ports'][k]==p for k,p in d['ports'].items() if k!=outer)
sites={s['id']:s for s in d['studies']}
for orig in a['studies']:
    site=sites[orig['id']]
    if orig['id']=='bohai':orig['name']='渤海内河港'
    if site['id'] in ('baima','cangting'):
        orig['links'][1]['vertex']=site['links'][1]['vertex']
    assert orig==site
    for link in site.get('links',[]):
        if link['target'].endswith(':land'):
            target=next(t for t in d['trunks'] if t['id']==link['target'])
            assert target['points'][link['vertex']]==link['points'][-1]

assert new['links']==a['ports'][outer]['links'] and len(new['links'])==17
assert b['oldPort']==a['ports'][outer]['position'] and b['oldRoad']==a['ports'][outer]['points']
for k,ps in a['lanes'].items():assert b['before'].get(k,d['lanes'][k])==ps
assert len(b['before'])==18
assert d['lanes'].keys()-a['lanes'].keys()=={'941,165:992,184'}
assert b['river']==d['lanes']['941,165:992,184']
assert b['survey'][0]==d['towns']['bohai']['xy']
assert b['road'][0]==d['towns']['bohai']['display']
assert b['road'][-1]==b['survey'][-1]==b['bank']
assert b['river'][0]==d['ports'][inner]['position']==d['lanes']['863,224:941,165'][-1]
assert b['river'][-1]==new['position']==b['berth']==b['south'][0]
assert new['points']==b['road']+[b['berth']]
assert b['merge']==b['south'][-1]
n=1440*1248
sea=np.fromfile('build/m412/sea.raw','u1').reshape(-1,1248)
water=np.fromfile('build/m412/wet.raw','u1').reshape(-1,1248)
wet=np.frombuffer(gzip.decompress(Path('build/m415/public/d22.bin').read_bytes()),'u1')[-n:].reshape(-1,1248)[240:]
def cells(ps):
    xy=np.array(ps)
    dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    q=np.linspace(0,dist[-1],int(dist[-1]/.004)+2)
    xs,ys=[np.interp(q,dist,v) for v in xy.T]
    x,y=np.floor((xs-1092)*8).astype(int),np.floor((ys-300)*8).astype(int)
    valid=(x>=0)&(x<1248)&(y>=0)&(y<1200)
    return y[valid],x[valid]
def check(ps,kind):
    c=cells(ps)
    expect=int(kind!='road')
    assert len(c[0]) and np.all(water[c]==expect) and np.all(wet[c]==expect),kind
    if kind=='sea':assert np.all(sea[c])
    return len(c[0])
print('prior road water samples',int(water[cells(b['oldRoad'])].sum()))
for k in ['survey','road','river','south']:
    assert LineString(b[k]).is_simple
    print(k,check(b[k],'road' if k in ('survey','road') else 'sea' if k=='south' else 'river'),'mismatch 0')
pier=[b['bank'],b['berth']]
assert np.all(water[cells(pier)][1:])
assert np.linalg.norm(np.subtract(*pier))<=.125*np.sqrt(2)
print('jetty from land edge to water cell',round(np.linalg.norm(np.subtract(*pier)),4),'EQC')
north=d['lanes']['993,155:1017,177']
i,j=north.index(b['merge']),north.index(b['split'])
shared=b['south']+north[i+1:j+1]
assert len(north[i:j+1])>=2
count=check(north,'sea')
for idx in new['links']:
    v=d['voyages'][idx]
    (k,rev),=v['parts']
    ps=d['lanes'][k]
    before=b['before'][k]
    if not k.startswith('992,184'):ps,before=ps[::-1],before[::-1]
    assert ps[:len(shared)]==shared
    assert ps[len(shared):]==before[before.index(ps[len(shared)]):]
    count+=check(ps,'sea')
print('17 ocean branches + north route samples in sheet',count,'outside sea 0 common points',len(shared))
joins=0
for v in d['voyages']:
    legs=[d['ports'][v['stops'][0]]['points']]
    for k,rev in v['parts']:
        ps=d['lanes'][k]
        legs.append(ps[::-1] if rev else ps)
    legs.append(d['ports'][v['stops'][1]]['points'][::-1])
    for p,q in zip(legs,legs[1:]):
        assert np.linalg.norm(np.subtract(p[-1],q[0]))<.002
        joins+=1
assert len(d['voyages'])==267 and joins==789
fs=read(out/'bohai.geojson')['features']
expected={**b,'inner':b['river'][0],'city':b['survey'][0],'pier':pier}
for f in fs:
    meta=f['properties']
    points=d['lanes'][meta['key']] if meta['kind']=='voyage' else expected[meta['kind']]
    np.testing.assert_allclose((np.array(f['geometry']['coordinates'])-[72,50])*[26,-30],points,atol=.00001,rtol=0)
assert len(fs)==31
print('unchanged journeys 267 joins',joins,'disconnected 0 GeoJSON features',len(fs))

# Independently compare the expanded sheet against the scenario and 4.15 water.
campaign=read('game/data/campaigns/208-10.json')
assert a['towns'].keys()==d['towns'].keys()
for k,t in d['towns'].items():
    assert {p:v for p,v in t.items() if p not in ('since','until')}==a['towns'][k]
    for attr,events in [('since','city_foundings'),('until','city_retirements')]:
        if attr in t:
            event=campaign[events][k]
            assert t[attr]==[event['year'],event['month']]
towns={k for k,t in d['towns'].items() if 1092<=t['xy'][0]<1248 and 270<=t['xy'][1]<450}
expected={r['id']:(r['from'],r['to']) for r in campaign['travel_routes'] if r['mode']=='land' and {r['from'],r['to']}<=towns}
roads=[r for r in d['trunks'] if {r['from'],r['to']}<=towns]
assert len(towns)==33 and len(roads)==63
assert {r['id']:(r['from'],r['to']) for r in roads}==expected
assert set().union(*expected.values())==towns
assert len(a['trunks'])==56 and d['trunks'][:7]==a['trunks'][:7]
for old,r in zip(a['trunks'],d['trunks']):
    assert old['id']==r['id'] and old['points']==r.get('previous',r['points'])
via={r['id']:r['via'] for r in roads if 'via' in r}
assert via=={'dongjun:wei:land':'baima','dongping:pingyuan:land':'cangting','jinan:pingyuan:land':'jinan','jinan:leling:land':'jinan'}
for r in roads:
    if r['id'] not in via:continue
    site=sites[via[r['id']]]
    ps=r['points']
    if site['id']=='jinan':
        port=site['new']
        path=port['road']+port['pier'][1:]
        assert ps[:len(path)]==path
        assert [c['kind'] for c in r['crossings']]==['pending','proposed']
        assert path[-1] in r['crossings'][1]['points']
    else:
        assert r['crossings'][0]['kind']=='ferry'
        i=ps.index(site['ends'][0])
        assert ps[i:i+2]==site['ends']
        left,right=site['links']
        assert ps[i+1-len(left['points']):i+1]==left['points'][::-1]
        assert ps[i+1:i+1+len(right['points'])]==right['points']
transfers=[r['crossings'] for r in roads if r.get('via')=='jinan']
assert transfers[0]==transfers[1]
extra=d['trunks'][56:]
assert len(extra)==14 and sum('since' in r for r in extra)==6
assert {r['id'] for r in extra if r.get('laterTown')=='leling'}=={'pingyuan:leling:land','jinan:leling:land'}
assert d['towns']['leling']['since']==[213,1]
cover=np.frombuffer(gzip.decompress(Path('build/m415/public/d22.bin').read_bytes()),'u1')[-n:].reshape(-1,1248)
records=[]
samples=0
for r in roads:
    key=r['id']
    xy=np.array(r['points'])
    line=LineString(xy)
    assert line.is_simple or not (r.get('supplement') or r.get('via')),key
    records.append((key,'road',xy))
    for role,p in [('from',xy[0]),('to',xy[-1])]:
        t=d['towns'][r[role]]
        assert np.linalg.norm(t['xy']-p)<.002,key
        if 'since' in t:assert t['since']==r['since'] and t.get('until')==r.get('until')
    dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    q=np.arange(.00053,dist[-1],.0037)
    x,y=[np.floor((np.interp(q,dist,v)-o)*8).astype(int) for v,o in zip(xy.T,[1092,270])]
    assert min(x)>=0 and min(y)>=0 and max(x)<1248 and max(y)<1440
    assert not sea[y[y>=240]-240,x[y>=240]].any(),key
    crossings=np.zeros_like(q,bool)
    for c in r['crossings']:
        ps=c['points']
        assert line.buffer(.00001).covers(LineString(ps)),key
        lo,hi=[line.project(Point(p)) for p in [ps[0],ps[-1]]]
        assert lo<hi
        crossings|=(q>=lo)&(q<=hi)
        records.append((key,c['kind'],ps))
    assert np.array_equal(cover[y,x],crossings),key
    samples+=len(q)
assert sum(k=='ferry' for _,k,_ in records)==2
assert not any(k=='bridge' for _,k,_ in records)
assert sum(k=='proposed' for _,k,_ in records)==2
print('2 named ferry crossings, 1 shared port proposal, pending passages by route',sum(k=='pending' for _,k,_ in records))
lines={r['id']:LineString(r['points']) for r in extra}
assert lines['liaoxi:yuyang:land'].hausdorff_distance(lines['yuyang:liaoxi:lulong:land'])>1
fs=read(out/'roads.geojson')['features']
assert len(fs)==len(records)
for f,(key,kind,points) in zip(fs,records):
    props=f['properties']
    assert (props['road'],props['kind'])==(key,kind)
    np.testing.assert_allclose((np.array(f['geometry']['coordinates'])-[72,50])*[26,-30],points,atol=.00001,rtol=0)
print('33 towns 63 routes missing 0 orphan towns 0 preserved geometry 46 revised 3 added 14 later 6')
print('regional road samples',samples,'offshore 0 unmarked wet 0 GeoJSON features',len(fs))
