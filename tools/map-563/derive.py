"""Compile the additive South Asian survey. Run from root with tools/map-502/env.sh."""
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

out = Path('docs/verification/map-563')
atlas = json.loads(Path('game/map-survey.js').read_text().split('=',1)[1].rstrip(';\n'))
edition = atlas['dates']['20810']
arcs = [np.array(raw).reshape(-1,2)/32 for raw in atlas['arcs']]
# Reserve the existing island and curve index before allocating new arcs.
island = json.loads(Path('game/map-zhouhu.js').read_text().split('=',1)[1].rstrip(';\n'))
arcs.append(np.array(island['arc']).reshape(-1,2)/32)
base = len(arcs)
with raster('docs/verification/map-554/water.tif') as src:
    mask = src.read(1,window=Window(312*8,750*8,270*8,800*8))


def wet(p):
    x,y = p
    return int(mask[int((y-450)*8),int(x*8)])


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


# The two outer arcs are split exactly at existing vertices. Their new
# mutual boundary runs through the Punjab plain, south of the foothills.
t,m = arcs[432],arcs[551]
east,west = (111,544),(35,560)
divide = ridge(east,(97,540),(83,548),(68,546),(52,557),west)
ta = arc(t[:96])
tb = ridge(t[95],(88,514),(98,522),(101,536),east)
tc = ridge(west,(29,554),t[154])
td = arc(t[154:])
ma = arc(m[:113])
mb = ridge(m[112],(119,559),east)
mc = ridge(west,(46,579),(47,591),m[159])
md = arc(m[159:])
assert atlas['shapes'][edition['taxila']][0]==[[376,-433]]
assert atlas['shapes'][edition['mathura']][0]==[[-551,-539,552]]
rings = {'taxila':[376,-td,-tc,-divide,-tb,-ta], 'mathura':[-551,-539,ma,mb,divide,mc,md]}
# Malwa / Satpura, Deccan and the lower Krishna hinterland. These are
# playable cores, not a reconstruction of the maximum extent of each realm.
a,b,c,d = (38,855),(150,859),(157,934),(106,1009)
north = ridge(a,(28,842),(19,822),(36,815),(37,799),(24,776),(42,773),
              (66,781),(89,759),(106,754),(128,770),(133,793),(158,807),(168,832),b)
satpura = ridge(b,(123,851),(96,867),(68,860),(53,865),a)
eastbank = ridge(b,(159,884),(177,910),c)
krishna = ridge(c,(141,943),(142,965),(119,972),d)
ghats = ridge(d,(82,1016),(60,980),(55,958),(44,933),(41,901),(31,886),a)
coast = ridge(c,(196,942),(207,969),(224,980),(212,997),(222,1018),
              (192,1046),(202,1067),(171,1074),(140,1051),(116,1055),d)
rings.update(ujjain=[north,satpura],paithan=[-satpura,eastbank,krishna,ghats],
             vijayapuri=[coast,-krishna])
polys = {k:sh.Polygon(trace(ring)) for k,ring in rings.items()}
for k,p in polys.items():
    assert p.is_valid,(k,sh.is_valid_reason(p))
    for q in polys.values():
        if p is not q:
            assert p.intersection(q).area==0
for epoch,row in atlas['dates'].items():
    for k in ('mathura','taxila'):
        assert row[k]==edition[k]
for i in set(i for row in atlas['dates'].values() for k,i in row.items() if k not in rings):
    for ring in atlas['shapes'][i][0]:
        q = sh.Polygon(trace(ring))
        if q.bounds[0]>230 or q.bounds[1]>1080:
            continue
        for k,p in polys.items():
            assert p.intersection(q).area<.001,(i,k,p.intersection(q).area)
line = sh.LineString([xy for w,pts in gis['roads'][520][2] for xy in pts])
print('common boundary, road outside',sh.LineString(arcs[divide-1]).length,
      line.difference(polys['mathura']|polys['taxila']).length)
assert (polys['taxila']|polys['mathura']).covers(line)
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
        ('ujjain','優禪尼','Ujjain',75.78,23.18),
        ('paithan','波提吒那','Paithan',75.38,19.48),
        ('vijayapuri','勝利城','Vijayapuri',79.23,16.52)):
    ideal = ((x-72)*26,(50-y)*30)
    # Pin to the nearest dry quarter-unit with dry approaches, not in the
    # exaggerated channel of the game river.
    ax,ay = (round(v*4) for v in ideal)
    choices = ([i/4,j/4] for i in range(ax-20,ax+21) for j in range(ay-20,ay+21))
    pt = min((q for q in choices if not any(wet((q[0]+u,q[1]+v)) for u in (-.5,0,.5)
                                              for v in (-.5,0,.5))),key=lambda q:dist(q,ideal))
    assert polys[key].contains(sh.Point(pt))
    print('seat',key,ideal,pt)
    sites[key]=[name,place,'城址附近陸地推定',x,y,'I']
    pins[key]=[pt,name,[round(2000+ideal[0],3),round(ideal[1],3)],None]


def location(k):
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
for u,v,via in [
        ('mathura','ujjain',[(142,693),(149,712),(137,730),(130,752),(112,769),(108,790)]),
        ('ujjain','paithan',[(94,822),(98,836),(84,851),(81,868),(91,884),(85,904)]),
        ('paithan','vijayapuri',[(107,926),(125,927),(132,944),(155,953),(172,970),(174,994)]),
        ('vijayapuri','madurai',[(180,1022),(169,1039),(176,1066),(161,1087),
                                (158,1118),(147,1134),(154,1166),(149,1183)])]:
    parts = crossings(smooth([location(u),*via,location(v)]))
    roads.append([u,v,parts,[]])
    path = [p for i,(_,points) in enumerate(parts) for p in points[int(i>0):]]
    routes.append([u,v,'plain',[[round(x,7),round(y,7)] for x,y in map(ll,path[1:-1])]])
    measured[f'{u}:{v}:land']=[[profile(parts)],[]]
    print(u,v,profile(parts),len(parts))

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
(out/'india.geojson').write_text(compact(dict(type='FeatureCollection',features=geo))+'\n')
sys.path.insert(0,'tools/map-558')
from curves import curve, coast_mask, cv2
shore = cv2.dilate(coast_mask(),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
controls = {i:c for i,a in enumerate(arcs[base:],base+1) if (c:=curve(a,shore))}
data = dict(base=base,curves=controls,arcs=[(a*32).astype(int).flatten().tolist() for a in arcs[base:]],
            shapes=areas,sites=pins,roads=roads)
Path('game/map-india.js').write_text('globalThis.GameIndia='+compact(data)+';\n')
Path('source/remake/india.py').write_text('"""Generated by tools/map-563/derive.py. Inferred regional cores."""\n'
    f'SITES = {sites!r}\nROUTES = {routes!r}\nMEASURED = {measured!r}\nNORMALS = {normals!r}\n')
