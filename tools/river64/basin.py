"""Recover only the named 1x river banks from the layered survey. No road input."""
from pathlib import Path
from hashlib import sha256
import json
import cv2
import numpy as np
import rasterio as rio
from rasterio.features import rasterize
from rasterio.windows import Window
from shapely.geometry import shape
from shapely.affinity import affine_transform
import fiona

X,Y,W,H = 1053,315,105,103
OUT = Path('docs/verification/river64')
WORK = Path('build/river64')
BASE = '59c0f97301d9dcdde07900e08e5d196a24129c2d'
SITE = OUT/'rivers.tif'
RIVERS = ('hutuo','zhang')
BOX = Window((X+312)*8,(Y+300)*8,W*8,H*8)
def compact(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'))

def previous():
    with rio.open('docs/verification/map-554/water.tif') as src:
        return src.read(1,window=BOX)

def sources():
    # 5.00 used 4.23 unexpanded water plus enlarged bank polygons.
    files = [Path(name) for name in ('build/m423/public/national.tif',
        'build/m425/public/banks425.geojson','build/m500/site/banks500.geojson',
        'docs/verification/map-554/world.gpkg','docs/verification/map-554/water.tif',
        'build/m554/shore.raw','build/m554/draw.cpp','build/m554/survey.h','build/m507/height.bin')]
    with (OUT/'inputs.sha256').open('w') as log:
        for p in files:
            h=sha256()
            with p.open('rb') as f:
                while block:=f.read(1<<22):
                    h.update(block)
            print(h.hexdigest(),p,sep='  ',file=log)
    with rio.open(files[0]) as src:
        box=Window((X-312)*8,Y*8,W*8,H*8)
        original=(src.read(6,window=box)==1).astype('u1')
        transform=src.window_transform(box)
    def bank(path, key, predicate):
        rows=json.loads(path.read_text())['features']
        return rasterize([f['geometry'] for f in rows if predicate(f['properties'][key],f['properties'])],
                         out_shape=original.shape,transform=transform,default_value=1,dtype='uint8')
    one=bank(files[1],'river',lambda k,p:k in RIVERS and p['scale']==1)
    enlarged=bank(files[2],'id',lambda k,p:k in RIVERS and p['ratio']==1.5)
    other=bank(files[2],'id',lambda k,p:k not in RIVERS)
    # Keep the exact reference window for independent checks without large drawing caches.
    with rio.open(OUT/'masks.tif','w',driver='GTiff',height=8*H,width=8*W,count=4,
                  dtype='uint8',crs='EPSG:4326',transform=transform,compress='deflate') as ds:
        for i,(k,m) in enumerate(zip(('original','base','wide','other'),(original,one,enlarged,other)),1):
            ds.write(m,i)
            ds.set_band_description(i,k)

def axes():
    with fiona.open('docs/verification/map-554/world.gpkg',layer='navigable') as src:
        for f in src:
            if f.properties['key'].split('-')[0] in RIVERS:
                yield dict(f.properties),shape(f.geometry)

def derive():
    with rio.open(OUT/'masks.tif') as ds:
        original,one,enlarged,other=ds.read()
        transform=ds.transform
    old=previous()
    wet=old.copy()
    wet[(enlarged==1)&(original==0)&(one==0)&(other==0)]=0
    # Reinstating the reference bed also undoes cuts at three old survey
    # exclusions, notably a dry intrusion over the axis near Changshan.
    wet |= one
    # Preserve every pre-existing component. Discard only newly detached
    # subpixel remnants of the retired 1.5x fringe.
    _,labels,areas,_=cv2.connectedComponentsWithStats(wet, connectivity=4)
    prior,_,_,_=cv2.connectedComponentsWithStats(old,connectivity=4)
    for i in np.unique(labels[cv2.dilate(old-wet*(old>0),np.ones((3,3),'u1'))>0]):
        if i and areas[i,4]<=3:
            assert not np.any(one[labels==i])
            wet[labels==i]=0
    assert cv2.connectedComponents(wet,connectivity=4)[0]==prior
    print('Removed and recovered',int((old>wet).sum()),int((wet>old).sum()))
    print('4.23, 1x, 1.5x, net reduction',original.sum(),one.sum(),enlarged.sum(),int(old.sum())-int(wet.sum()))
    features=[]
    for prop,line in axes():
        assert prop['scale']==1.5
        prop.update(scale=1,width=prop['base'],priorWidth=prop['width'])
        features.append(dict(type='Feature',geometry=line.__geo_interface__,properties=prop))
    assert len(features)==6
    (OUT/'reaches.geojson').write_text(compact(dict(type='FeatureCollection',features=features))+'\n')
    with rio.open(SITE,'w',driver='GTiff',height=8*H,width=8*W,count=1,dtype='uint8',
                  crs='EPSG:4326',transform=transform,compress='deflate') as ds:
        ds.write(wet,1)

if __name__=='__main__':
    import sys
    WORK.mkdir(exist_ok=True,parents=True)
    if '--sources' in sys.argv:
        sources()
    derive()
