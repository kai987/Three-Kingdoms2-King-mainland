"""Reproducible study database. This script never edits the campaign."""
import csv
import hashlib
import json
import math
import re
import sqlite3
from collections import Counter
from pathlib import Path
import fiona
import numpy as np
from rasterio.features import shapes
from scipy.ndimage import distance_transform_edt
from shapely.geometry import Point, LineString, box, mapping, shape
from shapely.ops import substring, linemerge
from shapely.affinity import scale
from research import sources, items

root=Path('build/m410')
out=Path('build/m411/public')
out.mkdir(parents=True,exist_ok=True)
doc=Path('docs/verification')
for line in (doc/'map-410/outputs.sha256').read_text().splitlines():
    digest,path=line.split()
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
survey=json.loads((doc/'map-d22/survey.json').read_text())
baseline=json.loads((root/'public/network.json').read_text())
ports={r['id']:r for r in baseline['ports']}
wet=np.fromfile(root/'banks.raw','u1').reshape(1200,1248)
area=box(114,35,120,40)
lanes=survey['lanes']+survey['channels']
routes=list(csv.DictReader((doc/'map-326/routes.tsv').open(),delimiter='\t'))
records=[]
features=[]
def pos(x,y):
    return (72+x/26,50-y/30)

def lane(i):
    seq=[pos(float(x),float(y)) for x,y in re.findall(r'[ML]([.0-9]+) ([.0-9]+)',lanes[i])]
    return LineString(seq).intersection(area)

def seashore():
    # The largest two open-water outlines intersect the east edge. Remove
    # exaggerated rivers before tracing the background, not historic data.
    opened=distance_transform_edt(distance_transform_edt(wet)<=27)<=27
    lines=[]
    for geo,_ in shapes(opened.astype('u1'),mask=opened):
        poly=shape(geo)
        if poly.area<5000 or poly.bounds[2]<1248:
            continue
        bounds=poly.exterior.intersection(box(.01,.01,1247.99,1199.99))
        main=max(getattr(bounds,'geoms',[bounds]),key=lambda q:q.length)
        if main.coords[0][1]>main.coords[-1][1]:
            main=main.reverse()
        lines.append(LineString([(114+x/208,40-y/240) for x,y in main.simplify(1.4).coords]))
    assert len(lines)==2
    return sorted(lines,key=lambda l:-l.bounds[3])

def zone(g,km):
    # Local equirectangular approximation centred on this geometry's latitude.
    dx=111.32*math.cos(math.radians(g.centroid.y))
    project=lambda geom,x,y:scale(geom,xfact=x,yfact=y,origin=(117,37.5))
    return project(project(g,dx,111.1).buffer(km,quad_segs=16),1/dx,1/111.1).intersection(area)

def distance(a,b):
    x,y=map(math.radians,a.coords[0]);u,v=map(math.radians,b.coords[0])
    h=math.sin((y-v)/2)**2+math.cos(y)*math.cos(v)*math.sin((x-u)/2)**2
    return round(12742*math.asin(math.sqrt(h)),1)

def onwater(p):
    return bool(wet[int((40-p.y)*240),int((p.x-114)*208)])

def add(r,role,g):
    assert g.is_valid and not g.is_empty and area.covers(g), (r['id'],role,g.bounds)
    props={k:r[k] for k in ('id','group','title','evidence','location','action','km','reason','caveat')}
    props.update(role=role,epoch='208-10',refs=' '.join(r['refs']),original=r.get('original',''),
                 shift_km=r.get('shift'),on_water=int(r['wet']) if 'wet' in r else None,
                 urls=' '.join(sources[s]['url'] for s in r['refs']))
    features.append(dict(type='Feature',id=r['id']+'-'+role,properties=props,geometry=mapping(g)))

north,south=seashore()
splits=[0]+[north.project(Point(*a)) for a in [(117.74,39.16),(118.10,37.72),(118.56,37.39)]]+[north.length]
assert splits==sorted(splits)
coasts=dict(zip(('north','west','mouth','south'),[substring(north,a,b) for a,b in zip(splits,splits[1:])]))
coasts['rizhao']=south
hypotheses={}
for entry in items:
    r=entry.copy()
    pts=r.pop('coords')
    key=r['id']
    group=r['group']
    assert r['refs'] and all(s in sources for s in r['refs'])
    old=None
    if group=='port':
        p=ports.pop(r['original'])
        old=Point(*pos(*p['p']))
        assert onwater(old)
        target=Point(*pts) if pts else old
        r['routes']=[t['route'] for t in routes if p['id'] in [t['fromPort'],t['toPort']]]
        r['type']=p['kind']
        r['shift']=distance(old,target)
        assert r['routes']
    elif group=='ferry':
        target=Point(*pts)
    elif group=='coast':
        old=coasts[key]
        target=LineString(pts) if pts else old
    else:
        if r['lanes']:
            lines=[lane(i) for i in r['lanes']]
            old=linemerge(lines) if len(lines)>1 else lines[0]
            assert old.geom_type=='LineString',key
        target=LineString(pts)
    if target.geom_type=='Point':
        r['wet']=onwater(target)
        line=hypotheses[r['parent']]
        nearest=line.interpolate(line.project(target))
        r['near']=distance(target,nearest)
        assert r['near']<=r['km'],(key,r['near'])
    hypotheses[key]=target
    if old is not None:
        add(r,'original',old)
    add(r,'proposal',target)
    add(r,'search',zone(target,r['km']))
    records.append(r)
assert not ports
assert len(hypotheses)==len(records)==35 and set(sources)=={k for r in records for k in r['refs']}
for a,b in [('yellow','mouth'),('ru','north'),('xin','ru'),('quan','xin'),('zhang','west'),('bai','yellow')]:
    assert hypotheses[a].intersects(hypotheses[b]),(a,b)
def dump(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
(out/'history.geojson').write_text(dump(dict(type='FeatureCollection',features=features)))
(out/'catalog.json').write_text(dump(dict(records=records,sources=sources)))

# Write the standard feature tables through GDAL, then add related attribute tables.
db=out/'d22-208.gpkg'
db.unlink(missing_ok=True)
fields={k:('int' if k in ('km','on_water') else 'float' if k=='shift_km' else 'str')
        for k in features[0]['properties']}
with fiona.Env(OGR_CURRENT_DATE='2000-01-01T00:00:00.000Z'):
    for ty,layer in [('Point','sites'),('LineString','courses'),('Polygon','search_areas')]:
        with fiona.open(db,'w',driver='GPKG',layer=layer,crs='EPSG:4326',
                        schema=dict(geometry=ty,properties=fields),SPATIAL_INDEX='NO') as f:
            f.writerecords(g for g in features if g['geometry']['type']==ty)
with sqlite3.connect(db) as c:
    c.executescript("""
    CREATE TABLE studies(fid INTEGER PRIMARY KEY, id TEXT UNIQUE, title TEXT, category TEXT,
        epoch TEXT, original_key TEXT, parent TEXT, action TEXT, evidence TEXT, location TEXT,
        reason TEXT, caveat TEXT, radius_km INTEGER, shift_km REAL, nearest_course_km REAL, game_water INTEGER);
    CREATE TABLE sources(fid INTEGER PRIMARY KEY, code TEXT UNIQUE, title TEXT, period TEXT, url TEXT, note TEXT);
    CREATE TABLE citations(fid INTEGER PRIMARY KEY, study TEXT REFERENCES studies(id), source TEXT REFERENCES sources(code), UNIQUE(study,source));
    CREATE TABLE route_links(fid INTEGER PRIMARY KEY, study TEXT REFERENCES studies(id), route TEXT, UNIQUE(study,route));
    """)
    for k,v in sources.items():
        c.execute('INSERT INTO sources VALUES(NULL,?,?,?,?,?)',(k,v['title'],v['date'],v['url'],v['note']))
    for r in records:
        c.execute('INSERT INTO studies VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
          (r['id'],r['title'],r['group'],'208-10',r.get('original'),r.get('parent'),r['action'],
           r['evidence'],r['location'],r['reason'],r['caveat'],r['km'],r.get('shift'),r.get('near'),r.get('wet')))
        for ref in r['refs']:
            c.execute('INSERT INTO citations VALUES(NULL,?,?)',(r['id'],ref))
        for route in r.get('routes',[]):
            c.execute('INSERT INTO route_links VALUES(NULL,?,?)',(r['id'],route))
    for k in ('studies','sources','citations','route_links'):
        c.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier) VALUES(?,'attributes',?)",(k,k))
    c.execute("UPDATE gpkg_contents SET last_change='2000-01-01T00:00:00.000Z'")
    c.commit()
    c.execute('VACUUM')
print('records',dict(Counter(r['group'] for r in records)),'features',len(features),'sources',len(sources))
for r in records:
    if 'wet' in r:
        print(r['id'],r['title'],r['action'],r.get('shift','-'),'wet' if r['wet'] else 'dry',r['near'])
