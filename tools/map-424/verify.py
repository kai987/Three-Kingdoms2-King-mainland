"""Read only the delivered files, without importing the routing/buffer code."""
from common import *
import rasterio,sqlite3,fiona
from shapely.geometry import LineString,Point
from collections import Counter

import sys
continuous='--continuous' in sys.argv
folder=Path('build/m425' if continuous else 'build/m424')
out=folder/'public'
prior=Path('build/m423/public')
d=read(out/'national.json')
before=read(prior/'national.json')
hydro=read(out/'water208.json')
base=read('build/m422/public/water208.json')
names={r['id']:r for r in hydro['items']}
assert len(names)==172 and len(d['channels'])==32
assert set(d['laneIndex'])=={k for k,v in d['paths'].items() if v['kind']=='river'}
def compare_lanes(db):
    return {k:v for k,v in db['paths'].items() if not continuous or v['kind']!='sea'}
assert compare_lanes(before)==compare_lanes(d) and before['canals']==d['canals']
for old in base['items']:
    k=old['id']
    f=names[k]
    if k not in d['channels']:
        assert old==f
        continue
    assert old['kind']=='river' and f['p']==old['p']
    for t,w in zip(old['widths'],f['widths']):
        assert t['modern_m']==w['modern_m'] and t['ids']==w['ids']
        if not continuous or k not in ('yellowUp','yellow','shared'):assert t['relative']==w['base']
for k,v in d['channels'].items():
    assert len(v['parts'])==3 and v['lanes']
    for i,t in enumerate(v['parts']):
        assert abs(t['width']-3*t['base'])<1e-8 and t['width']==names[k]['widths'][i]['relative']
        if i:assert v['parts'][i-1]['p'][-1]==t['p'][0]
if not continuous:assert all(t['base']==.875 for t in d['channels']['hun']['parts'])
assert len(read(out/'water208.geojson')['features'])==172
for file in ['national','water208']:
    with sqlite3.connect(out/(file+'.gpkg')) as db:
        assert db.execute('pragma integrity_check').fetchone()==('ok',)
        assert not db.execute('pragma foreign_key_check').fetchall()
        if file=='national':
            assert db.execute('select count(*) from navigable where abs(width-3*base)<0.00001').fetchone()==(96,)
            for table,num in [('roads',484),('ports',121),('ferries',len(d['fords'])+3),('landings',2*len(d['fords']))]:
                assert db.execute('select count(*) from '+table).fetchone()==(num,)
        else:assert db.execute('select count(*) from river where scale=3').fetchone()==(32,)
print('96 classified navigation edges, 32 natural rivers x 3 sections at 3x, all other 4.22 features and observed metres unchanged. Both GeoPackages OK.')
with rasterio.open(out/'national.tif') as tif,rasterio.open(prior/'national.tif') as original:
    assert tif.crs.to_epsg()==4326 and tif.bounds==original.bounds
    wet=tif.read(6).astype('u1')
    oldwet=original.read(6).astype('u1')
    assert (wet[oldwet>0]==oldwet[oldwet>0]).all()
    for k,(x,y,w,z) in [('overview',[312,0,1248,1200]),*grid()]:
        file=next(directory/(k+'.bin') for directory in (out,prior,D) if (directory/(k+'.bin')).exists())
        raw=gzip.decompress(file.read_bytes())
        i,j=ij([x,y])
        sl=np.s_[i:i+z*8,j:j+w*8]
        n=1 if k=='overview' else 8
        size=w*z*n*n
        assert len(raw)==9*size
        for band,start,fmt in zip(range(1,7),[0,2,4,6,7,8],['<i2','<u2','<u2','u1','u1','u1']):
            content=np.frombuffer(raw,fmt,size,start*size).reshape(z*n,w*n)
            expect=tif.read(band,window=sl)
            if n==1:expect=expect[4::8,4::8]
            assert np.array_equal(content,expect),(k,band)
        diff=wet[sl]!=oldwet[sl]
        if n==1:diff=diff[4::8,4::8]
        assert bool(diff.any())==(k in d['changedSheets'])
        if diff.any():
            bits=gzip.decompress((out/('added-'+k+'.bin')).read_bytes())
            assert np.array_equal(np.unpackbits(np.frombuffer(bits,'u1'),count=size),diff.ravel())
print('28 sheets, overview, six bands and comparison masks OK. Added cells',np.count_nonzero(wet!=oldwet))
def sample(p):
    q=np.asarray(p)
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
    u=np.linspace(0,s[-1],int(s[-1]*100)+2)
    return np.column_stack([np.interp(u,s,c)for c in q.T])
def water(p):return wet[tuple(ij(p).T)]
for e,b in zip(d['epochs'],before['epochs']):
    assert e['roads']==b['roads'] and e['active']==b['active'] and e['routes']==b['routes']
    assert not water([v['xy'] for v in e['active'].values()]).any()
    for n in e['roads']:
        r=d['roads'][n]
        assert r['p'][0]==e['active'][r['src']]['xy']
        if not r.get('pier'):assert r['p'][-1]==e['active'][r['dst']]['xy']
    assert set(e['fords']+e['reservedFords'])=={c['ford']for i in e['roads'] for c in d['roads'][i]['cross']if 'ford'in c}
assert len(d['epochs'])==30
def itinerary(db):
    return [dict(v,parts=[p for p in v['parts'] if not continuous or db['paths'][p[0]]['kind']!='sea']) for v in db['voyages']]
assert itinerary(d)==itinerary(before) and len(d['voyages'])==276
for v in d['voyages']:
    pos=d['ports'][v['stops'][0]]['position']
    for k,rev in v['parts']:
        points=d['paths'][k]['p'][::-1 if rev else 1]
        assert pos==points[0]
        pos=points[-1]
    assert pos==d['ports'][v['stops'][1]]['position']
for k,lane in d['paths'].items():
    if lane.get('event') not in a['later']:assert water(sample(lane['p'])).all(),k
print('30 openings and all seats preserved, 276 voyages continuous. No dry samples on permanent navigation lines.')
audit=['type\tid\toriginal\tcurrent\tresult']
for k,v in d['ports'].items():
    assert not water(v['bank'])
    cell=ij(v['bank'])
    if not water(v['position']):assert v.get('dates'),k
    else:assert wet[cell[0]-1:cell[0]+2,cell[1]-1:cell[1]+2].any(),k
    moved=v['priorBank']!=v['bank']
    audit.append(f"port\t{k}\t{xy(v['priorBank'])}\t{xy(v['bank'])}\t{'moved' if moved else 'held'}")
lines=[]
counter=Counter()
for n,r in enumerate(d['roads']):
    b=before['roads'][n]
    assert r['id']==b['id'] and r['src']==b['src'] and r['dst']==b['dst']
    line=LineString(r['p'])
    lines.append(line)
    assert line.is_simple or not LineString(b['p']).is_simple
    if 'pier'in r:
        port=d['ports'][r['dst']]
        assert r['p'][-1]==r['pier'][0]==port['bank'] and r['pier'][-1]==port['position']
        mask=water(sample(r['pier']))>0
        if mask[-1]:assert np.diff(mask).sum()==1,r['dst']
    # Independently sample each overwater portion. A painted road cannot
    # continue across new water without registered landings.
    intervals=[]
    for c in r['cross']:
        counter[c['kind']]+=1
        if c.get('event'):continue
        assert not water(c['p']).any()
        assert all(line.distance(Point(p))<1e-5 for p in c['p'])
        intervals.append(sorted(line.project(Point(p)) for p in c['p']))
    q=sample(r['p'])
    land=np.ones(len(q),bool)
    dist=np.linspace(0,line.length,len(q))
    for left,right in intervals:land[(dist>=left-1e-6)&(dist<=right+1e-6)]=False
    assert not water(q[land]).any(),(n,r['id'],q[land][water(q[land])>0][:2])
    audit.append(f"road\t{n}:{r['id']}\t{b['km']}\t{r['km']}\t{'changed' if b['p']!=r['p'] else 'held'}")
for k,v in d['fords'].items():
    assert not water(v['ends']).any() and water(sample(v['track'])).any()
    for n,j in v['members']:
        c=d['roads'][n]['cross'][j]
        assert c['ford']==k and c['p'] in (v['ends'],v['ends'][::-1])
        assert all(lines[n].distance(Point(p))<1e-5 for p in v['track'])
for k in sorted(set(before['fords'])|set(d['fords'])):
    old=before['fords'].get(k)
    new=d['fords'].get(k)
    audit.append('ford\t'+k+'\t'+str(xy(old['ends']) if old else '-')+'\t'+str(xy(new['ends']) if new else '-')+'\t'+('retired' if not new else 'new' if not old else 'retained'))
for v in d['studies'].values():
    if not v.get('ends'):continue
    assert not water(v['ends']).any() and water(sample(v['track424'])).any()
    for l in v['links']:
        assert l['points'][0]==v['ends'][l['side']] and not water(sample(l['points'])).any()
        point=Point(l['points'][-1])
        assert any(r['id']==l['target'] and lines[i].distance(point)<1e-5 for i,r in enumerate(d['roads']))
    audit.append('named\t'+v['id']+'\t'+str(xy(v['priorEnds']))+'\t'+str(xy(v['ends']))+'\tconnected')
(folder/'audit.tsv').write_text('\n'.join(audit)+'\n')
print('121 land-side ports, 134 approaches, 484 roads checked. All wet samples assigned.',sorted(counter.items()))
print(len(d['fords']),'planned sites, plus 3 named, six land connections. Active in 208',len(next(e for e in d['epochs'] if e['date']==20810)['fords']))
