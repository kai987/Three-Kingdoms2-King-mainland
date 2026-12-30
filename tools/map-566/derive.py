"""Compile the additive Central Asian survey. Run from root with tools/map-502/env.sh."""
import sys
import json
from pathlib import Path
from zipfile import ZipFile
from math import ceil, dist
import numpy as np
import shapely as sh
from rasterio import open as raster, features
from rasterio.io import MemoryFile
from rasterio.windows import Window
from affine import Affine

sys.path.insert(0,'tools/map-544')
from compile import gis, ll, profile, smooth, elevation

out = Path('docs/verification/map-566')
atlas = json.loads(Path('game/map-survey.js').read_text().split('=',1)[1].rstrip(';\n'))
arcs = [np.array(raw).reshape(-1,2)/32 for raw in atlas['arcs']]
# Reserve the existing island and curve index before allocating new arcs.
island = json.loads(Path('game/map-zhouhu.js').read_text().split('=',1)[1].rstrip(';\n'))
arcs.append(np.array(island['arc']).reshape(-1,2)/32)
india=json.loads(Path('game/map-india.js').read_text().split('=',1)[1].rstrip(';\n'))
assert india['base']==len(arcs)
arcs.extend(np.array(raw).reshape(-1,2)/32 for raw in india['arcs'])
base = len(arcs)
with raster('docs/verification/map-554/water.tif') as src:
    mask = src.read(1,window=Window(0,420*8,470*8,400*8))


def wet(p):
    x,y = p
    assert -312 <= x < 158 and 120 <= y < 520, p
    return int(mask[int((y-120)*8),int((x+312)*8)])


def trace(refs):
    return np.concatenate([arcs[abs(r)-1][::1 if r>0 else -1] for r in refs])


def arc(points):
    xy = np.rint(np.asarray(points)*32)/32
    arcs.append(xy[np.r_[True,np.any(np.diff(xy,axis=0),axis=1)]])
    return len(arcs)


def ridge(*points):
    # Fit the hand-bounded divides to local DEM crests. Keep nodes fixed.
    line = sh.LineString(smooth(points))
    stations = np.linspace(0,line.length,ceil(line.length/4)+1)
    knots = [points[0]]
    for t in stations[1:-1]:
        p = np.array(line.interpolate(t).coords[0])
        dx,dy = np.array(line.interpolate(t+1).coords[0])-p
        xy = [p+v*np.array([-dy,dx]) for v in range(-3,4)]
        knots.append(max(xy,key=lambda q:elevation(*q)-6*dist(p,q)**2-150*wet(q)))
    return arc(sh.LineString(smooth(knots+[points[-1]])).simplify(.14).coords)


# Inferred oasis cores. Shared divides are referenced with opposite signs.
a,b = (-106,274),(-83,307)
c,d = (-38,259),(-43,289)
kesh=ridge(a,(-105,282),(-95,288),(-98,298),b)
passage=ridge(c,(-44,267),(-37,275),d)
rings={
 'merv':[ridge((-292,355),(-282,336),(-258,330),(-244,315),(-220,318),(-211,334),
               (-220,357),(-234,369),(-228,389),(-243,410),(-258,397),(-265,381),(-288,380),(-292,355))],
 'khwarazm':[ridge((-308,239),(-303,218),(-277,209),(-275,230),(-254,239),(-245,254),
                    (-252,270),(-272,269),(-284,251),(-304,254),(-308,239))],
 'sogd':[ridge(b,(-92,318),(-123,323),(-142,319),(-161,333),(-185,326),(-199,312),
               (-188,292),(-165,300),(-148,289),(-137,296),(-126,277),a),kesh],
 'kangju':[ridge(a,(-115,257),(-106,228),(-80,218),(-91,242),(-71,242),(-57,230),(-39,241),c),
           passage,ridge(d,(-61,283),(-78,295),b),-kesh],
 'dayuan':[ridge(c,(-24,246),(-8,254),(-4,275),(12,269),(24,271),(21,294),(8,301),
                 (-8,295),(-31,299),d),-passage],
}
polys = {k:sh.Polygon(trace(ring)) for k,ring in rings.items()}
for k,p in polys.items():
    assert p.is_valid,(k,sh.is_valid_reason(p))
    for q in polys.values():
        if p is not q:
            assert p.intersection(q).area==0
for i in set(i for row in atlas['dates'].values() for k,i in row.items() if k not in rings):
    for ring in atlas['shapes'][i][0]:
        q = sh.Polygon(trace(ring))
        if q.bounds[0]>230 or q.bounds[1]>1080:
            continue
        for k,p in polys.items():
            assert p.intersection(q).area<.001,(i,k,p.intersection(q).area)
grid = (1050,1092)
dry = np.ones(np.prod(grid),dtype=bool)
for l,r in atlas['wet']:
    dry[l:r]=False
areas = {}
for k,p in polys.items():
    bins = features.rasterize([(p,1)],out_shape=grid,transform=Affine(2,0,-312,0,2,-300)).ravel()
    runs = np.flatnonzero(np.diff(bins,prepend=0,append=0)).reshape(-1,2).tolist()
    lat = 50-(np.flatnonzero(bins & dry)//1092*2-299)/30
    km2 = round(float(np.cos(np.radians(lat)).sum())*111.195**2*4/(26*30))
    areas[k]=[[rings[k]],km2,runs]
    print(k,km2,len(runs))

sites = {}
pins = {}
for key,name,place,x,y in (

        ('merv','木鹿','Gyaur Kala',62.185,37.66),
        ('khwarazm','托普拉克城','Toprak Kala',60.82,41.926),
        ('sogd','撒馬爾罕','Afrasiab',66.99,39.675),
        ('kangju','康卡','Kanka',68.98,40.81),
        ('dayuan','明鐵佩','Mingtepa',72.34,40.50)):
    ideal = ((x-72)*26,(50-y)*30)
    # Pin to the nearest dry quarter-unit with dry approaches, not in the
    # exaggerated channel of the game river.
    ax,ay = (round(v*4) for v in ideal)
    choices = ([i/4,j/4] for i in range(ax-20,ax+21) for j in range(ay-20,ay+21))
    pt = min((q for q in choices if not any(wet((q[0]+u,q[1]+v)) for u in (-.5,0,.5)
                                              for v in (-.5,0,.5))),key=lambda q:dist(q,ideal))
    assert polys[key].contains(sh.Point(pt))
    print('seat',key,ideal,pt)
    sites[key]=[name,place,'城址附近陸地推定',x,y,'X']
    pins[key]=[pt,name,[round(2000+ideal[0],3),round(ideal[1],3)],None]


def location(k):

    from compile import rim
    from remake.rim_sites import SURVEY
    if k in SURVEY:
        return next(row[2:] for row in rim['markers'] if row[0]==SURVEY[k])
    return (pins.get(k) or gis['dates']['20810']['sites'][k])[0]


def crossings(path):
    line = sh.LineString(path)
    last = 0
    parts=[]
    for t in np.linspace(0,line.length,ceil(line.length*16)+1):
        mode = wet(line.interpolate(t).coords[0])
        if not parts or parts[-1][0]!=mode:
            if parts:
                parts[-1][1].append(line.interpolate((last+t)/2).coords[0])
            parts.append([mode,[line.interpolate((last+t)/2).coords[0]]])
        parts[-1][1].append(line.interpolate(t).coords[0])
        last=t
    assert not parts[0][0] and not parts[-1][0]
    return [[w,[[round(x,5),round(y,5)] for x,y in sh.LineString(pts).simplify(.04).coords]]
            for w,pts in parts]


roads, routes, measured = [],[],{}

for u,v,terrain,via in [
    ('merv','emshi','desert',[(-240,372),(-226,379),(-215,390),(-193,397),(-174,395)]),
    ('merv','sogd','desert',[(-238,346),(-221,340),(-218,329),(-198,314),(-179,308),(-160,304)]),
    ('khwarazm','sogd','desert',[(-279,249),(-258,243),(-238,256),(-220,260),(-199,279),(-180,290),(-156,303)]),
    ('sogd','dalverzin','mountain',[(-137,317),(-134,329),(-122,345),(-116,351)]),
    ('sogd','kangju','plain',[(-119,305),(-112,295),(-102,291),(-97,280)]),
    ('kangju','dayuan','plain',[(-71,284),(-62,292),(-46,291),(-31,280),(-14,283)]),
    ('dayuan','shule','mountain',[(18,284),(24,294),(34,307),(40,312),(55,310),(66,315),(83,311)])]:
    parts = crossings(smooth([location(u),*via,location(v)]))
    roads.append([u,v,parts,[]])
    path = [p for i,(_,points) in enumerate(parts) for p in points[int(i>0):]]
    routes.append([u,v,terrain,[[round(x,7),round(y,7)] for x,y in map(ll,path[1:-1])]])
    measured[f'{u}:{v}:land']=[[profile(parts)],[]]
    print(u,v,measured[f'{u}:{v}:land'][0][0],len(parts))

series = {k:[] for k in sites}
for var in ('tavg','prec','tmin'):
    key = 'wc2.1_10m_'+var
    with ZipFile('build/m553/climate/'+key+'.zip') as z:
        values={k:[] for k in sites}
        for m in range(1,13):
            with MemoryFile(z.read(f'{key}_{m:02d}.tif')) as mem,mem.open() as src:
                for k, (value,) in zip(sites,src.sample([r[3:5] for r in sites.values()],masked=True)):
                    assert not np.ma.is_masked(value)
                    values[k].append(int(value) if var=='prec' else round(float(value),1))
        for k in sites:
            series[k].append(tuple(values[k]))
normals = {k:tuple(v) for k,v in series.items()}


def compact(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'))


def feature(key,shape):
    return dict(type='Feature',properties=dict(id=key,confidence='inferred'),
                geometry=sh.geometry.mapping(sh.transform(shape,lambda a:np.round(a/[26,-30]+[72,50],8))))


geo = [feature(k,p) for k,p in polys.items()]
geo += [feature(k,sh.Point(v[0])) for k,v in pins.items()]
geo += [feature(u+'-'+v,sh.LineString([p for _,pts in parts for p in pts])) for u,v,parts,_ in roads]
(out/'silk-road.geojson').write_text(compact(dict(type='FeatureCollection',features=geo))+'\n')
sys.path.insert(0,'tools/map-558')
from curves import curve, coast_mask, cv2
shore = cv2.dilate(coast_mask(),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
controls = {i:c for i,a in enumerate(arcs[base:],base+1) if (c:=curve(a,shore))}
data = dict(base=base,curves=controls,arcs=[(a*32).astype(int).flatten().tolist() for a in arcs[base:]],
            shapes=areas,sites=pins,roads=roads)
Path('game/map-silk-road.js').write_text('globalThis.GameSilkRoad='+compact(data)+';\n')
Path('source/remake/silk_road.py').write_text('"""Generated by tools/map-566/derive.py. Inferred regional cores."""\n'
    f'SITES = {sites!r}\nROUTES = {routes!r}\nMEASURED = {measured!r}\nNORMALS = {normals!r}\n')
