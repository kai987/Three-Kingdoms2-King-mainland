"""Verify source parity, registered journeys and the northern survey independently."""
import gzip, json
from pathlib import Path
import numpy as np
from shapely import LineString, get_coordinates, line_interpolate_point

out=Path('build/m416/public')
def read(p):return json.loads(Path(p).read_text())
def unpack(p):return gzip.decompress(Path(p).read_bytes())
def compare(ll,xy):np.testing.assert_allclose((np.array(ll)-[72,50])*[26,-30],xy,atol=.00001,rtol=0)

d=read(out/'atlas.json')
p=d['ports']
scenario=read('game/data/campaigns/208-10.json')
assert set(d['towns'])=={t['id'] for t in scenario['cities']}
assert len(d['towns'])==160 and len(p)==105 and len(d['voyages'])==267 and len(d['lanes'])+len(d['later'])==322
base=read('build/m410/public/network.json')
for k in ['bridges','ports','towns']:assert d['legacy'][k]==base[k]
assert d['legacy']['roads']==[r['d'] for r in base['roads']]
assert len(unpack('build/m410/public/layers.bin'))==2160*1800*8+1248*1200
assert d['history']==read('build/m411/public/catalog.json')['records']
features=read('build/m411/public/history.geojson')['features']
assert len(features)==len(d['historyShapes'])==99
for f,a in zip(features,d['historyShapes']):
    assert all(a[k]==f['properties'][k] for k in ('id','role'))
    assert a['type']==f['geometry']['type']
    compare(f['geometry']['coordinates'],a['points'])
sites=[]
routes=[]
unmatched=[]
for k in ['han','d22']:
    src=read('build/m415/public/'+k+'.json')
    sites+=src['sites']
    routes+=read('build/m414/public/'+k+'.json')['routes']
    n=src['height']*1248
    blob=unpack('build/m415/public/'+k+'.bin')
    atlas=unpack(out/(k+'.bin'))
    assert len(atlas)==10*n and atlas[:7*n]==blob
    assert set(atlas[9*n:])<=set(range(1,7))
    wet=np.frombuffer(blob[-n:],'u1').reshape(-1,1248)
    for key,a in p.items():
        x,y=(np.array(a['position'])-src['origin'])*8
        if 0<=x<1248 and 0<=y<len(wet) and not a.get('study'):
            unmatched.append('registry-only '+k+' '+key)
assert len(unmatched)==8
assert len(routes)==56 and routes==d['trunks']
assert len(sites)==22 and len(d['studies'])==24
for t in sites:
    if t['id']=='yuyang':t['name']='渔阳新河港'
assert sites==d['studies'][:-2]
for item in d['history']+d['studies']:
    assert item['refs'] and all(d['sources'][r]['url'].startswith('https://') for r in item['refs'])
print('source parity: 2 raster prefixes + fine grid, 35 records / 99 geometries, 56 roads, 22 prior surveys')
def sample(pts):
    line=LineString(pts)
    xy=get_coordinates(line_interpolate_point(line,np.arange(.0005,line.length-.00005,.002)))
    x,y=np.floor((xy-[1092,270])*8).astype(int).T
    assert x.min()>=0 and y.min()>=0 and x.max()<1248 and y.max()<1440
    return wet[y,x]

exports=read(out/'additions.geojson')['features']
assert len(exports)==12
for site in d['studies'][-2:]:
    berth=p[site['registry']]
    r=site['new']
    town=d['towns'][berth['id']]
    assert r['road'][0]==town['xy'] and site['game'][0]==town['display']
    assert r['road'][-1]==r['pier'][0] and r['pier'][-1]==berth['position']==site['game'][-1]
    assert r['pier'][-1][1]<300
    land=sample(r['road'])
    pier=sample(r['pier'])
    assert not land.any() and pier.all()
    rows={f['properties']['kind']:f['geometry']['coordinates'] for f in exports if f['properties']['id']==site['registry']}
    for key,coords in dict(road=r['road'],pier=r['pier'],city=town['xy'],port=berth['position'],landing=r['pier'][0],game=site['game']).items():
        compare(rows[key],coords)
    print(site['id'],'land samples',len(land),'pier',len(pier),'misclassified 0')
assert [v['id'] for v in d['voyages'][:-1]]==[r['id'] for group in ['river_routes','sea_routes','exploration_routes'] for r in scenario[group]]
assert [d['voyages'][i]['id'] for i in p['yan@936,84']['links']]==['zhangwu:yan:river','yan:yuyang:river']
gaps=[]
used=set()
for i,v in enumerate(d['voyages']):
    start,end=[p[k] for k in v['stops']]
    assert start['id']==v['from'] and end['id']==v['to']
    assert i in start['links'] and i in end['links']
    legs=[start['points']]
    for k,rev in v['parts']:
        used.add(k)
        legs.append(d['lanes'][k][::-1] if rev else d['lanes'][k])
    legs.append(end['points'][::-1])
    for a,b in zip(legs,legs[1:]):
        gaps.append(float(np.linalg.norm(np.subtract(a[-1],b[0]))))
    if 'yan' in [v['from'],v['to']] or v['group']=='canal':
        points=np.concatenate([sample(leg) for leg in legs[1:-1]])
        assert points.all()
        print(v['id'],'water samples',len(points),'dry 0')
assert max(gaps)<.002
assert len(d["later"])==9 and len(used)==297 and len(d['extras'])==38
print('journeys',len(d['voyages']),'berths',len(p),'legs',len(used),'joins',len(gaps),'max gap EQC',round(max(gaps),7))
unmatched+=['unused lane '+k for k in sorted(d['lanes'].keys()-used)]
unmatched+=['unused road '+a['key'] for a in d['extras']]
for key,c in d['canals'].items():
    if c['opens'][0]>208:
        assert d['later'][key] not in d['lanes'].values()
        unmatched.append('later canal '+key)
for h in d['history']:
    if not any(f['id']==h['id'] and f['role']=='original' for f in d['historyShapes']):
        unmatched.append('proposal only '+h['id'])
(out.parent/'unmatched.txt').write_text('\n'.join(unmatched)+'\n')
