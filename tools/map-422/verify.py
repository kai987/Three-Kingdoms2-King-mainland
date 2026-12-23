"""Independent checks against 4.21, vector exports and GRWL segment identifiers."""
from collections import Counter
from pathlib import Path
from itertools import combinations
from statistics import median
import json, math, sqlite3
from shapely.geometry import shape, Point, LineString, Polygon
from shapely import union_all, get_parts
import fiona

out=Path('build/m422/public')
d=json.loads((out/'water208.json').read_text())
prior=json.loads(Path('build/m421/public/national.json').read_text())
items={a['id']:a for a in d['items']}
assert d['year']==208 and len(items)==len(d['items'])
assert len(prior['strokes'])==len(d['ledger'])==220 and len(prior['tiles'])==28
assert len(prior['epochs'])==30 and len(prior['canals'])==14
for i,(old,r) in enumerate(zip(prior['strokes'],d['ledger'])):
    pts=old.get('aligned') or (prior['paths'][old['replacement']]['p'] if old.get('replacement') else old['p'])
    assert r['old']==[[round(x/26+72,6),round(50-y/30,6)] for x,y in pts]
    assert r['targets']==[k for k,a in items.items() if i in a['old']]
    assert bool(r['targets'])!=bool(r.get('excluded'))
print('4.21 records',len(d['ledger']),'archived only',[i for i,r in enumerate(d['ledger']) if r.get('excluded')])
print('types',sorted(Counter(a['kind'] for a in items.values()).items()))
print('evidence',sorted(Counter(a['evidence'] for a in items.values()).items()),'location',sorted(Counter(a['location'] for a in items.values()).items()))
for r in d['items']+d['ledger']:
    assert r['refs'] and r['note'] and all(d['sources'][k]['url'].startswith('https://') for k in r['refs'])
print('references',len(d['sources']))
geo=json.loads((out/'water208.geojson').read_text())['features']
vectors={r['properties']['id']:shape(r['geometry']) for r in geo}
assert set(vectors)==set(items)
for r in geo:
    a=r['properties']
    assert a['year']==208 and a['ancient_m'] is None and a['urls']
    g=vectors[a['id']]
    assert g.is_valid and g.is_simple and not g.is_empty and g.length>0,a['id']
    assert all(math.isfinite(v) for v in g.bounds)
    if a['join'] and a['join']!='未接待核':
        assert Point(g.coords[-1]).distance(vectors[a['parent']])<.00001,a['id']
db=out/'water208.gpkg'
with sqlite3.connect(db) as con:
    assert con.execute('pragma integrity_check').fetchone()==('ok',)
    assert con.execute('select count(*) from sources').fetchone()[0]==len(d['sources'])
    assert con.execute('select count(*) from controls').fetchone()[0]==23
    assert con.execute('select count(*) from archive421').fetchone()[0]==220
for kind in {a['kind'] for a in items.values()}:
    with fiona.open(db,layer=kind) as layer:
        assert layer.crs.to_epsg()==4326 and len(layer)==sum(a['kind']==kind for a in items.values())
        for f in layer:
            assert shape(f.geometry).equals_exact(vectors[f.properties['id']],1e-8)
print('GIS exports valid',len(geo),'features',len(fiona.listlayers(db)),'tables')
sea=union_all([Polygon(p[0],p[1:]) for p in d['sea']])
assert sea.is_valid
for k in ['shared','yellow','jiang','huai','xi','r139','ji']:
    assert Point(items[k]['p'][-1]).distance(sea.boundary)<.001,k
for a in d['items']:
    if a['method']=='局部复原':assert vectors[a['id']].difference(sea.boundary.buffer(.0001)).is_empty
    if a['kind']=='river':assert vectors[a['id']].intersection(sea).length<.001,a['id']
print('coastal revisions',sorted(a['id'] for a in d['items'] if a['method']=='局部复原'))
for k in ['qing','zhuo']:assert items[k]['p'][-1]==items['zhang']['p'][0]
assert items['zhang']['p'][-1]==items['hutuo']['p'][-1]==items['shared']['p'][0]
assert items['pinglu']['p'][0] in items['shared']['p']
assert items['qinghe']['p'][-1] in items['shared']['p']
assert vectors['r140'].disjoint(vectors['hutuo'])
assert vectors['zhang'].disjoint(vectors['baigou'])
assert vectors['r191'].disjoint(vectors['r149'])
for k in ['zhang','hutuo','shared','yellow']:
    assert len(items[k]['control_refs'])==len(items[k]['anchors'])
    assert all(set(t['refs'])<=set(items[k]['refs']) for t in items[k]['control_refs'])
    if k=='yellow':continue
    along=[vectors[k].project(Point(x,y)) for n,x,y in items[k]['anchors']]
    assert len(along)>=4 and along==sorted(set(along))
    assert all(vectors[k].distance(Point(x,y))<.00001 for n,x,y in items[k]['anchors'])
    print(k,'controls',len(along),'GRWL',[b['modern_m'] for b in items[k]['widths']])
rivers=[k for k,a in items.items() if a['kind']=='river']
cross=[]
for a,b in combinations(rivers,2):
    l,r=vectors[a],vectors[b]
    if not l.intersects(r):continue
    for hit in get_parts(l.intersection(r)):
        if hit.length>.001 or min(hit.distance(q.boundary) for q in (l,r))>.007:
            cross.append((a,b))
assert not cross,cross
print('river pairs',len(list(combinations(rivers,2))),'interior conflicts',len(cross))
with fiona.open('zip://build/m422/width.zip') as src:
    valid={int(f.id):f.properties['width_med_'] for f in src.filter(bbox=(84,10,132,50)) if f.properties['lakeFlag']==0}
unmatched=[]
count=0
for k,a in items.items():
    if not a['rank']:continue
    assert len(a['widths'])==3
    for i,r in enumerate(a['widths']):
        assert r['relative']>0
        if not r['ids']:
            assert r['modern_m'] is None
            if a['kind']=='river':unmatched.append(k+'-'+str(i+1))
        else:
            count+=1
            assert a['kind']=='river' and r['modern_m']==round(median(valid[j] for j in r['ids']))
print('modern comparisons',count,'unmatched thirds',len(unmatched),'ancient measurements 0')
print('unmatched',','.join(unmatched))
print('joins pending',[k for k,a in items.items() if a.get('join')=='未接待核'])
