"""Map 5.10. Project the 5.07 evidence once, route on the complete survey grid."""
import json, shutil, sqlite3
from pathlib import Path
import fiona
import numpy as np
from skimage.graph import route_through_array
from shapely.geometry import box, LineString, mapping
from scipy.ndimage import gaussian_filter, distance_transform_edt
z=Path('build/m510')
original=Path('docs/verification/map-507/atlas')
out=Path('docs/verification/map-510/atlas')
out.mkdir(exist_ok=True,parents=True)
def dump(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def read(name):
    return json.loads((original/(name+'.geojson')).read_text())['features']
sites=read('places')
ranges=read('ranges')
hydro=json.loads((z/'hydro.geojson').read_text())['features']
def project(p):
    return [round((p[0]-72)*26,5),round((50-p[1])*30,5)]
points={}
for site in sites:
    p=site['properties']
    pt=site['geometry']['coordinates']
    p['gameX'],p['gameY']=project(pt)
    assert abs(p['x']-312-p['gameX'])<.001 and abs(p['y']-300-p['gameY'])<.001
    points[p['id']]=pt
# These are hypotheses for a geographical overlay, not march weights or attested historical roads.
roads=[
 ('taxila','569531631',[(72.24,33.91)]),
 ('569531631','59942',[(71.13,34.09)]),
 ('59942','59885',[]),('59885','59668',[]),
 ('59668','961886',[(68.91,35.4),(68.71,36.05)]),
 ('961886','961905',[]),('961886','971886',[]),('971886','971739',[]),
 ('khovd','orkhon',[]),('orkhon','tuul',[]),('tuul','kerulen',[]),
 ('selenga','tuul',[]),('selenga','orkhon',[]),
 ('kerulen','suli',[]),('tuul','kebi',[]),('kebi','budu',[])]
dem=np.fromfile('build/m507/height.bin','<i2').reshape(4200,4368).astype('f')
shore=np.memmap(z/'shore.raw','<i2','r',shape=(16800,17472))
old=np.memmap('build/m506/shore.raw','<i2','r',shape=(14400,14976))
wet=shore[2::4,2::4]>0
wet[600:,624:]=np.memmap('build/m506/shore.raw','<i2','r',shape=(14400,14976))[2::4,2::4]>0
cost=1+.0005*np.maximum(0,dem-1300)+np.hypot(*np.gradient(gaussian_filter(dem,1.1)))/55
cost+=wet*7+np.maximum(0,distance_transform_edt(wet)-2)*45
def cell(pt):
    x,y=project(pt)
    return int((300+y)*2),int((312+x)*2)
# The generalized river stroke covers two sites. Keep source coordinates
# intact, routing only their visual endpoints to the nearest dry terrace.
for site in sites:
    p=site['properties']
    key=p['id']
    if key not in ('971886','orkhon'):continue
    x,y=project(points[key])
    candidates=[]
    for j in range(-36,37):
        if key=='971886' and j>=0:continue
        for i in range(-36,37):
            xx,yy=x+i/8,y+j/8
            depth=shore[int((yy+300)*8),int((xx+312)*8)] if xx<0 or yy<0 else old[int(yy*8),int(xx*8)]
            if depth<-85:candidates.append((i*i+j*j,xx,yy))
    _,xx,yy=min(candidates)
    points[key]=[72+xx/26,50-yy/30]
    p['displayX'],p['displayY']=xx,yy
    print('bank',key,xx,yy)
def trace(a,b):
    start,end=cell(a),cell(b)
    i,j=np.maximum(0,np.minimum(start,end)-50)
    r,s=np.maximum(start,end)+51
    path,_=route_through_array(cost[i:r,j:s],(start[0]-i,start[1]-j),(end[0]-i,end[1]-j))
    return [a]+[[(x+j+.5)/52+60,60-(y+i+.5)/60] for y,x in path[1:-1]]+[b]
routes=[]
game=[]
fords=[]
for a,b,via in roads:
    stops=[points[a],*via,points[b]]
    line=[stops[0]]
    for p,q in zip(stops,stops[1:]):
        line.extend(trace(p,q)[1:])
    symbol='trail' if a.isalpha() and a!='taxila' else 'road'
    key=a+'-'+b
    def feature(kind,geom):
        return dict(type='Feature',geometry=geom,properties=dict(id=key,origin=a,destination=b,kind=kind,confidence='推定',basis='5.07 / DEM / 5.10 water'))
    # Retain route bends and end nodes, sample crossings against the actual painted water mask.
    simple=LineString(line).simplify(.012)
    routes.append(feature(symbol,mapping(simple)))
    native=[project(p) for p in simple.coords]
    mask=[]
    for one,two in zip(native,native[1:]):
        count=max(1,int(np.ceil(np.linalg.norm(np.subtract(one,two))*12)))
        for x,y in np.linspace(one,two,count,endpoint=False):
            water=shore[int((y+300)*8),int((x+312)*8)] if x<0 or y<0 else old[int(y*8),int(x*8)]
            mask.append((round(x,4),round(y,4),water>0))
    spans=[]
    for l,r in np.flatnonzero(np.diff([False,*[p[2] for p in mask],False])).reshape(-1,2):
        segment=[list(mask[max(0,l-1)][:2]),list(mask[min(len(mask)-1,r)][:2])]
        spans.append(segment)
        fords.append(feature('crossing',dict(type='LineString',coordinates=[[x/26+72,50-y/30] for x,y in segment])))
    game.append([key,symbol,native,spans])
    print(key,len(native),len(spans))
markers=[]
for key in dict.fromkeys(k for a,b,_ in roads for k in [a,b]):
    if key in ('taxila','budu','suli'):continue
    tier=('large' if key=='569531631' else 'outpost' if key=='59885' else 'normal') if key.isdigit() else ('camp' if key in ('selenga','kebi') else 'pasture')
    markers.append([key,tier,*project(points[key])])
    print(key,'water' if wet[cell(points[key])] else 'land')
Path('game/map-rim-data.js').write_text('// Generated by tools/map-510/survey.py. Native coordinates.\n'+
 'globalThis.GameRimData='+dump(dict(markers=markers,routes=game))+';\n')
db=out/'world.gpkg'
shutil.copyfile('build/m502/public/world.gpkg',db)
tiles=[dict(type='Feature',geometry=mapping(box(72+6*i,45-5*j,78+6*i,50-5*j)),properties=dict(tile=f'eqc-{i}-{j}',x=i*156,y=j*150,px=16)) for i in range(-2,12) for j in range(-2,12)]
for label,features in [('panels',tiles),('places',sites),('ranges',ranges),('hydro',hydro),('routes',routes),('crossings',fords)]:
    assert features
    (out/(label+'.geojson')).write_text(dump(dict(type='FeatureCollection',features=features))+'\n')
    props={k:'str' if isinstance(v,(dict,str,list)) else 'float' for f in features for k,v in f['properties'].items() if v is not None}
    with fiona.open(db,'w',driver='GPKG',layer='rim_'+label,crs='EPSG:4326',schema=dict(geometry='Unknown',properties=props)) as g:
        for f in features:
            p=f['properties']
            row={k:dump(p[k]) if isinstance(p.get(k),(dict,list)) else p.get(k) for k in props}
            g.write(dict(geometry=f['geometry'],properties=row))
    print(label,len(features))
with sqlite3.connect(db) as con:
    con.execute("UPDATE gpkg_contents SET last_change='2026-01-01T00:00:00.000Z' WHERE table_name LIKE 'rim_%'")
    assert con.execute('pragma integrity_check').fetchone()[0]=='ok'
