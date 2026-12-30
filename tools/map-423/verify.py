"""Independent read-back of the 4.23 survey and the previous candidate list."""
from common import *
from shapely.geometry import Point,LineString
import sqlite3,rasterio

out=Path('build/m423/public')
old=read(D/'national.json')
d=read(out/'national.json')
with sqlite3.connect(out/'national.gpkg') as db:
    assert db.execute('pragma integrity_check').fetchone()==('ok',)
    assert not db.execute('pragma foreign_key_check').fetchall()
    for layer,n in dict(roads=484,ports=121,seats=4270,ferries=162,landings=318,valleys=3,lanes=315).items():
        assert db.execute('select count(*) from '+layer).fetchone()==(n,)
with rasterio.open(out/'national.tif') as t, rasterio.open(D/'national.tif') as base:
    assert t.crs.to_epsg()==4326 and t.bounds==base.bounds
    wet=t.read(6)
    change=np.argwhere(wet!=base.read(6))
    assert (wet[tuple(change.T)]==1).all()
    x,y=np.asarray(xy(pt(change))).T
    huai=(x>119.45)&(x<119.63)&(y>34)&(y<34.19)
    assert huai.sum()==20 and (huai|((x>122)&(x<124)&(y>40.9)&(y<42))).all()
    for k,(x,y,w,h) in grid():
        file=out/(k+'.bin')
        raw=gzip.decompress((file if file.exists() else D/file.name).read_bytes())
        i,j=ij([x,y])
        for band,offset,code in zip(range(1,7),[0,2,4,6,7,8],['<i2','<u2','<u2','u1','u1','u1']):
            a=np.frombuffer(raw,code,w*h*64,offset*w*h*64).reshape(h*8,w*8)
            assert np.array_equal(t.read(band,window=((i,i+h*8),(j,j+w*8))),a),k
    assert gzip.decompress((out/'overview.bin').read_bytes())[-1248*1200:]==wet[4::8,4::8].astype('u1').tobytes()
    print('GeoPackage OK. 28 sheets x 6 bands and overview match. Huai cells 20, Hun cells',len(change)-20)
def water(p):
    return wet[tuple(ij(p).T)]
def probe(p):
    p=np.asarray(p)
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    u=np.linspace(0,s[-1],int(s[-1]*80)+2)
    return water(np.column_stack([np.interp(u,s,v) for v in p.T]))

matches=['original_road\toriginal_cross\tsite\troad_id\tbank_A_lon_lat\tbank_B_lon_lat']
assigned=set()
mouth=[]
for n,r in enumerate(old['roads']):
    updated=d['roads'][n]
    assert r['id']==updated['id']
    for j,c in enumerate(r['cross']):
        if c['kind']!='津渡候选':continue
        pos=np.mean(c['p'],axis=0)
        options=[(np.linalg.norm(pos-np.mean(q['p'],axis=0)),k,q) for k,q in enumerate(updated['cross']) if q.get('ford')]
        diff,k,q=min(options)
        if n in (67,230) and xy(pos)[0]>119.45 and xy(pos)[1]>34:
            assert q.get('huai')
            mouth.append(q['ford'])
        else:
            assert diff<=1.001 and (n,k) not in assigned,(n,j,diff)
        assigned.add((n,k))
        matches.append('\t'.join(map(str,[n,j,q['ford'],r['id'],*xy(d['fords'][q['ford']]['ends'])])))
assert len(matches)==329 and len(mouth)==4 and len(set(mouth))==1
(out.parent/'matches.tsv').write_text('\n'.join(matches)+'\n')
records=set()
for key,f in d['fords'].items():
    assert not water(f['ends']).any() and probe(f['track']).any(),key
    assert [f['track'][0],f['track'][-1]]==f['ends']
    for n,j in f['members']:
        assert (n,j) not in records
        records.add((n,j))
        road=d['roads'][n]
        c=road['cross'][j]
        assert c['kind']=='津口' and c['ford']==key and c['p'] in (f['ends'],f['ends'][::-1])
        line=LineString(road['p'])
        assert all(line.distance(Point(p))<1e-5 for p in f['track']),(key,n,j)
assert len(records)==332 and assigned<=records and len(records-assigned)==6
assert d['studies']==old['studies']
for n,r in enumerate(d['roads']):
    assert not any(c['kind']=='津渡候选' for c in r['cross'])
    if not LineString(r['p']).is_simple:
        assert n<len(old['roads']) and not LineString(old['roads'][n]['p']).is_simple,n
print('328 original candidates matched, unmatched 0. Huai 4 to',mouth[0],'. Added 6. All 332 tracks on roads, 318 dry landings. No new self-intersections.')
assert len(d['epochs'])==len(old['epochs'])==30
for e,b in zip(d['epochs'],old['epochs']):
    assert e['active']==b['active'] and e['routes']==b['routes'] and e['roads']==b['roads']+d['valleys'][1:]
    assert not water([v['xy'] for v in e['active'].values()]).any()
    roads=[d['roads'][i] for i in e['roads']]
    assert set(e['fords']+e['reservedFords'])=={c['ford'] for r in roads for c in r['cross'] if 'ford' in c}
    if e['date']==20810:assert len(e['fords'])==135 and e['reservedFords']==['ford037','ford056']
    for r in roads:
        assert r['p'][0]==e['active'][r['src']]['xy']
        if 'pier' in r:
            assert r['p'][-1]==r['pier'][0] and r['pier'][-1]==d['ports'][r['dst']]['position']
        else:assert r['p'][-1]==e['active'][r['dst']]['xy']
    for f in d['studies'].values():
        for l in f.get('links',[]):
            paths=[r['p'] for r in roads if r['id']==l['target'] or r['src']==l['target'] and r.get('pier')]
            paths.extend(t['points'] for s in d['studies'].values() for t in s.get('links',[]) if t['id']==l['target'])
            assert min(Point(l['points'][-1]).distance(LineString(p)) for p in paths)<.001
for n in d['valleys']:
    r=d['roads'][n]
    assert len(r['profile'])==72 and all(Point(p).distance(LineString(r['p']))<.3 for _,p in r['controls'])
assert d['roads'][74]['p']==old['roads'][74]['p']
print('30 openings, all road ends and named ferry approaches connected. 135 active + 2 reserved in 208, 159 overall. Valley controls and profiles OK.')
for k in ['luzon@1134,925','xuantu@1205,23']:
    port=d['ports'][k]
    r=next(r for r in d['roads'] if r['dst']==k)
    assert r['p'][-1]==port['bank'] and not probe(r['p']).any() and water(port['position'])
assert d['voyages']==old['voyages'] and d['canals']==old['canals']
for v in d['voyages']:
    at=d['ports'][v['stops'][0]]['position']
    for key,rev in v['parts']:
        p=d['paths'][key]['p'][::-1 if rev else 1]
        assert p[0]==at
        at=p[-1]
    assert at==d['ports'][v['stops'][1]]['position']
read_later=read("build/m420/public/atlas.json")["later"]
for v in d['paths'].values():
    if v.get('event') not in read_later:assert probe(v['p']).all()
print('Two dry port roads, wet berths, all',len(d['voyages']),'voyages matched, canals unchanged, baseline water lanes dry samples 0.')
