"""Read back the delivered atlas and test all openings independently of UI."""
from common import *
import sqlite3,rasterio,collections
from shapely.geometry import LineString,Point
d=read(D/'national.json')
with sqlite3.connect(D/'national.gpkg') as c:
    assert c.execute('PRAGMA integrity_check').fetchone()==('ok',)
    assert not c.execute('PRAGMA foreign_key_check').fetchall()
    for table,key in [('seats',4270),('ports',121),('lanes',315),('hydro_reference',220),('roads',len(d['roads']))]:
        assert c.execute(f'select count(*) from {table}').fetchone()[0]==key
with rasterio.open(D/'national.tif') as f:
    assert f.crs.to_epsg()==4326 and np.allclose(f.bounds,[84,10,132,50])
    wet=f.read(6)
    for k,(x,y,w,h) in grid():
        buf=gzip.decompress((D/(k+'.bin')).read_bytes())
        i,j=ij([x,y])
        for b,offset,code in zip(range(1,7),[0,2,4,6,7,8],['<i2','<u2','<u2','u1','u1','u1']):
            tile=np.frombuffer(buf,code,w*h*64,offset*w*h*64).reshape(h*8,w*8)
            assert np.array_equal(f.read(b,window=((i,i+h*8),(j,j+w*8))),tile),k
assert len(d['tiles'])==28 and sum(bool(t['towns']) for t in d['tiles'].values())==22
print('WGS84 GeoPackage integrity OK, all 28 raster sheets match 6 GeoTIFF bands')
def travel(points):
    pts=np.array(points)
    distance=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    t=np.linspace(0,distance[-1],int(distance[-1]*80)+2)
    return np.column_stack([np.interp(t,distance,v)for v in pts.T])
def checkwater(p):
    vals=wet[tuple(ij(travel(p)).T)]
    return len(vals),int((vals==0).sum())
samples=dry=0
for k,v in d['paths'].items():
    if v.get('event') in a['later']:continue
    n,bad=checkwater(v['p'])
    if bad:print('dry',k,bad)
    dry+=bad
    samples+=n
print('registered baseline and coastal samples',samples,'dry',dry)
assert not dry
assert d['voyages'][:267]==a['voyages']
for v in d['voyages']:
    pos=d['ports'][v['stops'][0]]['position']
    for k,rev in v['parts']:
        line=d['paths'][k]['p']
        if rev:line=line[::-1]
        assert pos==line[0],(v['id'],pos,line[0])
        pos=line[-1]
    assert pos==d['ports'][v['stops'][1]]['position'],v['id']
assert len(d['voyages'])==276
print('267 baseline voyages and 9 later works: all directed parts and port endpoints matched')
for t in d['joins']:
    for edge,pos in [(t['edge'],0),(t['host'],-1)]:
        assert LineString(d['paths'][edge]['p']).distance(Point(t['p'][pos]))<1e-5,t
def reach(date,proposals=False):
    def live(v):
        return all(available(k) for k in [v.get('event')] if k) and (not v.get('dates') or any(available(k) for k in v['dates']))
    def available(k):
        y,m=d['canals'][k]['opens']
        return y*100+m<=date
    graph=collections.defaultdict(set)
    def connect(x,y):
        graph[x].add(y)
        graph[y].add(x)
    for v in d['paths'].values():
        if v['kind']!='explore' and live(v):connect(*v['nodes'])
    for t in d['joins']:
        if (not t['proposed'] or proposals) and available(t['event']) and live(d['paths'][t['host']]):
            connect(d['paths'][t['edge']]['nodes'][1],d['paths'][t['host']]['nodes'][1])
    seen=set()
    todo=[d['ports']['bohai@992,184']['node']]
    while todo:
        x=todo.pop()
        if x not in seen:
            seen.add(x)
            todo+=list(graph[x]-seen)
    return [k for k,v in d['ports'].items() if live(v) and v['node'] not in seen]
for t in [18402,20810,27911]:
    off=reach(t)
    print(t,'without direct sea access',off,'including proposals',reach(t,True))
    assert not any({'sea','explore'}&set(d['ports'][k]['modes']) for k in off)
assert set(reach(20810))==set(reach(27911,True))=={'jincheng@292,278','shuofang@428,112'}
for k,c in d['canals'].items():
    for key in c['edges']:assert d['paths'][key]['event']==k
    assert c['start']<c['opens']
print('canal states',len(d['canals']),'intersections',len(d['joins']),'unverified cuts',sum(t['proposed']for t in d['joins']))
seen=set()
via=set()
moved=set()
ports=set()
sites={}
for e in d['epochs']:
    original=read('game/data/'+e['file'])
    assert set(original['active_cities'])==set(e['active'])
    roads=[d['roads'][i]for i in e['roads']]
    used=set()
    pairs=set()
    accesses=set()
    for r in roads:
        assert r['p'][0]==e['active'][r['src']]['xy']
        used.add(r['src'])
        if 'pier'in r:
            assert r['p'][-1]==r['pier'][0] and r['pier'][-1]==d['ports'][r['dst']]['position']
            assert d['ports'][r['dst']]['id']==r['src']
            accesses.add(r['dst'])
        else:
            assert r['p'][-1]==e['active'][r['dst']]['xy']
            pair=frozenset([r['src'],r['dst']])
            assert pair not in pairs and len(pair)==2
            pairs.add(pair)
            used.add(r['dst'])
    ports.update(accesses)
    assert used==set(e['active']),(e['date'],set(e['active'])-used)
    assert accesses=={k for k,v in d['ports'].items()if v['id'] in used}
    expected=set()
    for r in original['travel_routes']:
        if r['mode']!='land':continue
        stops=max((v['via'] for v in r.get('transit_variants',[])),key=len,default=[])
        chain=[j for j in [r['from'],*stops,r['to']] if j in used]
        if len(chain)<2:continue
        seen.add(r['id'])
        if stops:via.add(r['id'])
        assert chain==e['routes'][r['id']]
        expected.update(frozenset(pair) for pair in zip(chain,chain[1:]))
    assert pairs==expected
    for k,v in e['active'].items():
        assert wet[tuple(ij(v['xy']))]==0 and region(v['xy'])==v['tile']
        sites.setdefault(k,set()).add(tuple(v['xy']))
        if v['xy']!=d['towns'][k]['old']:moved.add(k)
    for f in d['studies'].values():
        if 'ends' not in f:continue
        for link in f['links']:
            assert link['points'][0]==f['ends'][link['side']]
            at=Point(link['points'][-1])
            targets=[r['p'] for r in roads if r['id']==link['target'] or r['src']==link['target'] and r.get('pier')]
            targets.extend(t['points'] for s in d['studies'].values() for t in s.get('links',[]) if t['id']==link['target'])
            assert min(at.distance(LineString(p))for p in targets)<.001
    print(e['date'],'seats',len(used),'land',len(pairs),'approaches incl. reserved',len(accesses),'6 ferry heads OK')
assert len(seen)==303 and len(sites)==160 and len(via)==27 and len(ports)==121
print('matched',len(seen),'transit chains',len(via),'positions',sum(map(len,sites.values())),'changed vs 208 chart',sorted(moved))
print('outside scope',d['unpaired'],'unused reference lanes',d['unassigned'])
print('review',[(s['index'],s['key'],s['deviation']) for s in d['strokes'] if s.get('flag')])
assert all(t['sources'] for t in d['towns'].values())
print('regional name references',sum('attestation' in t for t in d['towns'].values()))
print('no individual seat URL', [k for k,t in d['towns'].items() if not t['sources'] and k not in ['hanzhong','xicheng']])
print('no independent road history', [k for k,t in d['catalog'].items() if t['mode']=='land' and not t.get('history')])
survey_samples=0
for v in d['strokes']:
    p=d['paths'][v['replacement']]['p'] if v.get('replacement') else v.get('aligned',v['p'])
    n,bad=checkwater(p)
    if bad:print('bad course',v['key'],bad)
    assert not bad
    survey_samples+=n
print(len(d['strokes']),'course references, samples',survey_samples,'dry 0')
