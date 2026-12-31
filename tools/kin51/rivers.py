"""Read-only comparison of the user's 842x1002 screenshot to the 279-11 map."""
from pathlib import Path
import json
import sqlite3
import sys

from shapely import from_wkb
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Point

sys.path.insert(0, 'tools/map-512')
from sites import city_positions

# The screen transform is fitted using the towns, independently of river points.
survey = json.loads(Path('game/map-gis-data.js').read_text().split('GameGISData=')[1].strip().rstrip(';'))
seats = {k:q for date,k,t,p,q in city_positions(survey) if date=='27911'}
pins = dict(xinxing=(26,299), changshan=(327,358), zhongshan=(419,264),
            dai=(375,8), yan=(646,12), bohai=(749,352), henei=(149,911))
scale, left, top = 6.42, 1051.93015576, 303.32679128
def screen(p):
    return (p[0]-left)*scale, (p[1]-top)*scale

def project(raw):
    offset = 8+(0,32,48,48,64)[(raw[3]>>1)&7]
    return affine_transform(from_wkb(raw[offset:]),
                            [26*scale,0,0,-30*scale,(-72*26-left)*scale,(50*30-top)*scale])

db = sqlite3.connect('file:docs/verification/map-554/world.gpkg?mode=ro', uri=True)
strokes = {}
for key,name,raw,base,width,ratio,lanes in db.execute(
    "SELECT key,river,geom,base,width,scale,lanes FROM navigable WHERE river LIKE '%昌亭%' ORDER BY key"):
    strokes[key] = project(raw)
    print(key,name,base,width,ratio,lanes)
    assert ratio == 1.5 and abs(width - base*ratio) < 1e-6
print('Towns (pin,projected)')
for key,pt in pins.items():
    print(key,pt,tuple(round(v,1) for v in screen(seats[key])))
lines = [LineString(list(map(screen, path[1]))) for path in survey['paths'].values()
         if path[0]=='river' and len(path[1])>1]
for name,samples in [('hutuo',[(108,258),(184,275),(297,301),(414,335),(483,330),(598,348)]),
                     ('zhang',[(252,681),(316,687),(393,607),(452,534),(520,436),(571,371)])]:
    print('Screen point / nearest mapped reach / residual px / nearest river route px')
    for point in samples:
        spot=Point(point)
        error,segment=min((g.distance(spot),k) for k,g in strokes.items())
        print(point,segment,round(error,1),round(min(g.distance(spot) for g in lines),1))
        assert segment.startswith(name) and error < 15
print('Referenced lane and voyages')
lane='831,198:879,168'
print(lane,tuple(round(v) for v in LineString(list(map(screen,survey['paths'][lane][1]))).bounds))
for r in survey['voyages']:
    if any(part[0]==lane for part in r['parts']):
        print(r['id'])
