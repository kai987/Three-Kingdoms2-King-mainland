"""The dry end, shipping berth and painted quay have different jobs."""
from areas import *
import csv
import fiona
import shapely as sh
from shapely.geometry import Point,LineString,box as rectangle,mapping
from shapely.ops import nearest_points
from collections import defaultdict
import shutil,sqlite3
r=setup()
data=r.gis
with rasterio.open(out/'water.tif') as src:
    field=src.read(1)
assert field.shape==r.size
roads=defaultdict(list)
for source,k,parts,pier in data['roads']:
    if not pier:continue
    assert source==k.split('@')[0]
    bank,berth,_=data['ports'][k]
    assert np.allclose(bank,pier[0]) and np.allclose(berth,pier[-1])
    roads[k].append(LineString([p for wet,points in parts for p in points]+pier))
channels=defaultdict(list)
for v in data['voyages']:
    if v['group']=='canal':
        for key in v['stops']:
            channels[key].extend(LineString(data['paths'][key][1]) for key,_ in v['parts'])
assert len(roads)==len(data['ports'])==145
pins={}
features=[]
rows=[('key','kind','bank_x','bank_y','berth_x','berth_y','icon_x','icon_y','shore_distance','road_distance','width')]
for key,(a,b,m) in data['ports'].items():
    anchor=Point(a)
    x,y=np.floor((np.asarray(a)+r.origin)*8).astype(int)
    assert field[y,x]==0
    wet=field[y-18:y+19,x-18:x+19]>0
    class_id='canal' if 'canal' in m else 'river' if m==['river'] else 'sea'
    # Clip only the neighbourhood used to measure the current shoreline.
    def ll(i,j):return [(x+i-18)/8-312,(y+j-18)/8-300]
    land=sh.union_all([rectangle(*ll(i,j),*ll(i+1,j+1)) for j,i in zip(*np.nonzero(~wet))]) if class_id=='canal' else None
    if land is not None:
        # GIS canals have round ends and a full stroke of 1.85 map units.
        course=sh.union_all(channels[key]).buffer(.925,quad_segs=32)
        dry=land.difference(course)
        if not dry.contains(anchor) or dry.boundary.distance(anchor)>.125:
            landing=nearest_points(anchor,dry.boundary)[1]
            crossing=sh.union_all(roads[key]).intersection(dry.boundary)
            if not crossing.is_empty and crossing.distance(anchor)<=landing.distance(anchor)+.10:
                landing=nearest_points(anchor,crossing)[1]
            pins[key]=[round(v,5) for v in landing.coords[0]]
        point=Point(pins.get(key,a))
        gap=dry.boundary.distance(point)
    else:
        point=anchor
        gap=min(rectangle(*ll(i,j),*ll(i+1,j+1)).distance(point) for j,i in zip(*np.nonzero(wet)))
        u,v=np.floor((np.asarray(b)+r.origin)*8).astype(int)
        assert field[v,u]>0
    road_gap=max(p.distance(point) for p in roads[key])
    assert gap<=.125 and road_gap<=1.39,(key,gap,road_gap)
    rows.append((key,class_id,*a,*b,point.x,point.y,round(gap,6),round(road_gap,6),2.8))
    props=dict(key=key,kind=class_id,bank_x=a[0],bank_y=a[1],berth_x=b[0],berth_y=b[1],icon_x=point.x,icon_y=point.y,width=2.8)
    features.append(dict(type='Feature',geometry=mapping(Point(72+point.x/26,50-point.y/30)),properties=props))
with (out/'ports.tsv').open('w') as f:csv.writer(f,delimiter='\t',lineterminator='\n').writerows(rows)
literal=json.dumps(pins,indent=1).replace('[\n  ','[').replace(',\n  ',', ').replace('\n ]',']')
source=Path('game/map-gis.js')
text=source.read_text()
start=text.index(' const canalLandings=')
end=text.index(' const landing=',start)
replacement=' const canalLandings='+literal.replace('\n','\n ')+';\n'
if '--install' in sys.argv:source.write_text(text[:start]+replacement+text[end:])
else:assert text[start:end]==replacement
print('Bank positions:',len(features)-len(pins),'open canal adjustments:',len(pins),'max gap:',max(v[-3] for v in rows[1:]))
world=out/'world.gpkg'
shutil.copyfile(prior/'world.gpkg',world)
def layer(name,geom,rows):
    keys={k:'str' if isinstance(v,str) else 'float' for k,v in rows[0]['properties'].items()}
    with fiona.open(world,'w',driver='GPKG',layer=name,crs='EPSG:4326',schema=dict(geometry=geom,properties=keys)) as dest:
        dest.writerecords(rows)
    with fiona.open(world,layer=name) as src:assert len(src)==len(rows)
layer('shore_icons','Point',features)
layer('channel_repairs','LineString',json.loads((out/'channels.geojson').read_text())['features'])
with sqlite3.connect(world) as conn:
    conn.execute("update gpkg_contents set last_change='2000-01-01T00:00:00.000Z' where table_name in ('shore_icons','channel_repairs')")
    assert conn.execute('pragma integrity_check').fetchone()==('ok',)
