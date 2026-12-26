"""Compare the overview approximation to the original 5.56 area integration for Cao Cao."""
import csv
import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio import features
from affine import Affine
import shapely as sh

def read(name):
    return json.loads(Path('game/map-'+name+'.js').read_text().split('=',1)[1].strip(';\n'))
atlas=read('survey')
arcs=[np.array(a).reshape(-1,2)/32 for a in atlas['arcs']]
sites=json.loads(Path('build/m550/rivers/report/map559/openings.json').read_text())['catalog']['20810']['sites']
offset=np.array([312,300])
km=sx=sy=seats=0
with rasterio.open('docs/verification/map-554/water.tif') as src:
    for key,row in sites.items():
        if row[4]!='wei':
            continue
        seats+=1
        rings,area,_=atlas['shapes'][atlas['dates']['20810'][key]]
        poly=sh.Polygon()
        for ring in rings:
            line=np.concatenate([arcs[abs(ref)-1][::1 if ref>0 else -1] for ref in ring])
            poly=poly.symmetric_difference(sh.Polygon(line))
        x0,y0=np.floor((np.array(poly.bounds[:2])+offset)*2).astype(int)
        x1,y1=np.ceil((np.array(poly.bounds[2:])+offset)*2).astype(int)
        nr,nc=y1-y0,x1-x0
        inside=features.rasterize([poly],out_shape=(nr,nc),transform=Affine(.5,0,x0/2-312,0,.5,y0/2-300),dtype='uint8')
        wet=src.read(1,window=((4*y0,4*y1),(4*x0,4*x1))).reshape(nr,4,nc,4).sum(axis=(1,3))
        dry=inside*(16-wet)
        y=(np.arange(y0,y1)+.5)*.5-300
        x=(np.arange(x0,x1)+.5)*.5-312
        weight=(111.195**2/(26*30*4))*np.cos(np.radians(50-y/30))
        mass=dry*weight[:,None]/16
        assert round(mass.sum())==area,key
        km+=mass.sum()
        sx+=mass.sum(axis=0)@x
        sy+=mass.sum(axis=1)@y
assert seats==65
centroid=np.array([sx,sy])/km
with Path('build/m560/distances.tsv').open() as f:
    match=next(r for r in csv.DictReader(f,delimiter='\t') if r['epoch']=='20810' and r['owner']=='wei')
print('208 Cao Cao. Seats',seats,'land km2',round(float(km),4),'survey centre',centroid)
def distance(key):
    return float(np.linalg.norm(centroid-[float(match[key+'x']),float(match[key+'y'])]))
print('title-bin centre error',distance('centre_'),'before',distance('previous_'),'after',distance(''))
assert distance('')<distance('previous_')/2
