"""Independent comparison of the shipped geometry, public survey and wet cells."""
from common import *
from collections import Counter
import sqlite3, math
folder=Path('build/m426')
d=read(folder/'public/world.json')
prev=read('build/m425/public/national.json')
game=json.loads(Path('game/map-gis-data.js').read_text().split('globalThis.GameGISData=')[1].strip()[:-1])
wet=np.memmap(folder/'water.raw','u1',mode='r',shape=(14400,14976))
def water(p):return wet[tuple((np.asarray(p)*8).astype(int)[...,::-1].T)]
def sample(p):
    q=np.asarray(p)
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
    u=np.linspace(0,s[-1],int(s[-1]*100)+2)
    return np.column_stack([np.interp(u,s,c)for c in q.T])
def near(a,b):return math.dist(a,b)<.00001
assert len(d['tiles'])==48 and len(d['towns'])==214 and len(d['epochs'])==30
for k,t in d['tiles'].items():
    x,y,w,h=t['bounds']
    blob=next(Path('build/m'+v+'/public/'+k+'.bin')for v in ['426','425','423','421'] if Path('build/m'+v+'/public/'+k+'.bin').exists())
    raw=gzip.decompress(blob.read_bytes())
    assert len(raw)==9*w*h*64
    assert np.array_equal(np.frombuffer(raw,'u1',offset=8*w*h*64).reshape(h*8,w*8),wet[y*8:(y+h)*8,x*8:(x+w)*8]),k
with sqlite3.connect(folder/'public/world.gpkg')as db:
    assert db.execute('pragma integrity_check').fetchone()==('ok',)
    for table,n in [('ports',145),('roads',569),('seats',5890),('lanes',328),('voyages',324)]:
        assert db.execute('select count(*) from '+table).fetchone()==(n,)
print('48 sheets including 33 occupied, water cells match. GeoPackage OK.')
assert prev['roads']==d['roads'][:484] and prev['voyages']==d['voyages'][:276]
stats=Counter()
unpaired=[]
for e,b in zip(d['epochs'],prev['epochs']):
    g=game['dates'][str(e['date'])]
    assert g['roads']==e['roads'] and e['active'].items()>=b['active'].items()
    assert len(g['sites'])==len(e['active'])==len(b['active'])+54
    connected=set()
    for k,v in e['active'].items():
        assert v['xy']==g['sites'][k][0] and not water(v['xy'])
    for i in e['roads']:
        r=d['roads'][i]
        assert r['p'][0]==e['active'][r['src']]['xy']
        if not r.get('pier'):assert r['p'][-1]==e['active'][r['dst']]['xy']
        connected.update([r['src'],r['dst']])
    for k in sorted(set(e['active'])-connected):unpaired.append((e['date'],k))
    stats['seats']+=len(e['active'])
    stats['roads']+=len(e['roads'])
print('30 openings',dict(stats),'unpaired seats',len(unpaired),unpaired[:5])
(folder/'unpaired.json').write_text(json.dumps(unpaired)+'\n')
for k,v in d['ports'].items():
    assert not water(v['bank'])
    assert water(v['position']) or v.get('dates')
assert set(d['ports'])=={r['dst'] for r in d['roads']if 'pier'in r}
for v in d['voyages']:
    pos=d['ports'][v['stops'][0]]['position']
    for k,rev in v['parts']:
        points=game['paths'][k][1][::-1 if rev else 1]
        assert near(pos,points[0]),v['id']
        pos=points[-1]
    assert near(pos,d['ports'][v['stops'][1]]['position'])
for k,lane in d['paths'].items():
    if lane.get('event') not in a['later']:assert water(sample(game['paths'][k][1])).all(),k
print('145 ports, 324 continuous voyages. Permanent lanes stay in water.')
cross=Counter()
assert len(game['roads'])==len(d['roads'])
for i,r in enumerate(d['roads']):
    src,dst,parts,pier=game['roads'][i]
    assert [src,dst]==[r['src'],r['dst']]
    if pier:
        port=d['ports'][dst]
        assert near(pier[0],port['bank']) and near(pier[-1],port['position'])
    prev=r['p'][0]
    for flag,ps in parts:
        assert near(prev,ps[0]),(i,prev,ps[0])
        prev=ps[-1]
        if not flag:assert not water(sample(ps)).any(),(i,r['id'])
    assert near(prev,r['p'][-1])
    cross.update(t['kind']for t in r['cross'])
print('569 continuous roads, no unregistered wet samples.',dict(cross))
checks=[line.split() for i in range(4)for line in (folder/f'art{i}.log').read_text().splitlines()]
assert {k for k,n,e in checks}=={f'{i}-{j}'for i in range(12)for j in range(12)}
assert not sum(int(e)for k,n,e in checks)
print('144 tiles. Clear road buffer pixels',sum(int(n)for k,n,e in checks))
