"""Publish a playable layer alongside, never over, the earlier evidence and proposals."""
from pathlib import Path
from hashlib import sha256
from shutil import copyfile
import json,sqlite3
import fiona
import shapely
from shapely.geometry import Point,LineString,Polygon,mapping
from curves import points,shapes,out
from data import keys,sites,rim,names,ll
from remake import world_campaign as w

dest=Path('build/m503/public/map514')
dest.mkdir(exist_ok=True,parents=True)
starts=json.loads((out/'openings.json').read_text())
assert len(starts)==30 and sum(s['fictional'] for s in starts)==6
geo=json.loads((out/'geometry.json').read_text())
replica=json.loads(Path('build/m514/shapes.json').read_text())
assert all(geo[k]==v for k,v in replica.items())
polys=shapes(geo['paths'])
union=shapely.union_all(list(polys.values()))
assert len(union.geoms)==2 and not any(p.interiors for p in union.geoms)
source=json.loads(Path('docs/verification/map-510/atlas/places.geojson').read_text())
refs={r['properties']['id']:r['properties'] for r in source['features']}
pins={};lines=[];boundaries=[];offices=[];crossings=[]
def feature(geometry,**values):
    return {'geometry':mapping(geometry),'properties':values}
for raw,kind,x,y in rim['markers']:
    k=keys[raw]
    prop=refs[raw]
    name,seat,note,lon,lat,_=sites[k]
    assert [lon,lat]==ll([x,y])
    pin=Point(lon,lat)
    km=geo['areas'][k]
    boundary=Polygon([ll(p) for p in polys[k].exterior.coords])
    assert boundary.is_valid and boundary.contains(pin)
    pins[k]=dict(raw=raw,kind=kind,name=name,seat=seat,lon=lon,lat=lat,x=x,y=y,area=km,
        survey=[prop['gameX'],prop['gameY']],sourceHeight=prop['height'],confidence=prop['loc'],
        basis=prop['note'],sources=prop['refs'],names=names[k],path=geo['paths'][k])
    boundaries.append(feature(boundary,site=k,km2=km,basis='遊戲地形分區，非考定國界'))
    for s in starts:
        row=s['seats'][k]
        offices.append(feature(pin,scenario=s['id'],year=s['year'],site=k,realm=row['owner'],
                               governor=names[k][0],guard=names[k][1],troops=row['troops'],
                               candidate=row['clerk'],seed=2026))
routes={}
for raw,style,pts,piers in rim['routes']:
    a,b=(keys[i] for i in raw.split('-'))
    route=a+':'+b+':land'
    d=geo['routes'][raw]
    line=LineString(points(d))
    if a in sites and b in sites:
        assert line.difference(union).length<.01,route
    lines.append(feature(LineString([ll(p) for p in line.coords]),route=route,kind=style,bridges=len(piers)))
    for p,q in piers:crossings.append(feature(LineString([ll(p),ll(q)]),route=route))
    routes[route]=dict(d=d,piers=piers)
assert len(crossings)==6
db=out/'world.gpkg'
copyfile('docs/verification/map-512/world.gpkg',db)
layers={}
def write(layer,kind,rows):
    schema={k:{int:'int',str:'str',float:'float'}[type(v)] for k,v in rows[0]['properties'].items()}
    with fiona.open(db,'w',layer=layer,driver='GPKG',crs='EPSG:4326',
                    schema=dict(geometry=kind,properties=schema)) as f:f.writerecords(rows)
    with fiona.open(db,layer=layer) as f:
        assert len(f)==len(rows)
        layers[layer]=len(f)
write('playable_sites','Point',[feature(Point(p['lon'],p['lat']),site=k,survey=p['raw'],name=p['name'],
    kind=p['kind'],evidence=p['confidence'],seat=p['seat']) for k,p in pins.items()])
write('playable_districts','Polygon',boundaries)
write('playable_roads','LineString',lines)
write('playable_bridges','LineString',crossings)
write('playable_openings','Point',offices)
with sqlite3.connect(db) as con:
    con.execute("UPDATE gpkg_contents SET last_change='2026-12-24T00:00:00.000Z' WHERE table_name LIKE 'playable_%'")
    assert con.execute('PRAGMA integrity_check').fetchone()==('ok',)
    assert not con.execute('PRAGMA foreign_key_check').fetchall()
print(layers)
print('Smooth regions, 2 components, no holes or positive intersections')
for path in ('world.gpkg',):copyfile(out/path,dest/path)
copyfile(Path(__file__).with_name('index.html'),dest/'index.html')
copyfile('game/assets/map-426/expanded.webp',dest/'expanded.webp')
(dest/'portraits').mkdir(exist_ok=True)
for ident in list(pins)+['taxila','danhan','east_xianbei']:
    for role in ('chief','guard'):
        f=f'world-{ident}-{role}.webp'
        copyfile(Path('game/assets/frontier')/f,dest/'portraits'/f)
for name in {row['portrait'] for s in starts for row in s['seats'].values()}:
    copyfile(Path('game/assets/frontier')/(name+'.webp'),dest/'portraits'/(name+'.webp'))
polities={k:w.POLITIES[k[6:]] for k in set(w.LATE_OWNERS[p] for p in sites)}
extra={id:[w.SITES[id][0],*w.position(w.SITES[id][3:5])] for id in ('taxila','danhan','east_xianbei')}
(dest/'survey.json').write_text(json.dumps(dict(pins=pins,routes=routes,scenarios=starts,
    polities=polities,extra=extra),ensure_ascii=False,separators=(',',':'))+'\n')
print(sha256(db.read_bytes()).hexdigest())
