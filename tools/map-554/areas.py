"""Fixed 5.51 windows, local pixel coordinates on 8 samples per game unit."""
from pathlib import Path
import sys,os
import json
import numpy as np
import cv2
import rasterio
from rasterio.windows import Window
cv2.setNumThreads(1)
root=Path('build/m554')
out=Path(os.environ.get('MAP_554_OUT','docs/verification/map-554'))
prior=Path('docs/verification/map-548')
areas=[
 ('patna',(84.81,26.00),(85.80,25.30),(85.15,25.73),(85.53,25.57)),
 ('mekong',(104.10,12.05),(108.35,8.1),(105.7,10.3),(107.2,9.22)),
 ('irrawaddy',(93.38,18.38),(97.15,15.25),(95.4,17.65),(95.26,15.5)),
 ('bengal',(87.25,24.58),(91.38,21.03),(89.25,23.95),(90.55,21.15))]
def pix(ll):
    return np.floor((np.asarray(ll)-[60,60])*[208,-240]).astype(int)
def box(area):
    x,y=pix(area[1])
    w,h=pix(area[2])-[x,y]
    return Window(x,y,w,h)
def read(layer,area):
    with rasterio.open(layer) as f:return f.read(1,window=box(area))
def base(wet):
    return np.where(wet[:,:,None],np.array([156,126,35]),np.array([87,125,132])).astype('u1')
def grid(img,step=50):
    for y in range(0,len(img),step):
        for x in range(0,img.shape[1],step):
            img[y,x]=255
            if x==0 or y==0 or (x%200==0 and y%200==0):
                cv2.putText(img,str(x if not y else y if not x else f'{x} {y}'),(x+1,y+11),0,.36,(230,230,230))
    return img
def setup():
    sys.path.insert(0,'tools/map-548')
    import rivers
    return rivers
extra=[('chao',(99.6,14.3),(101.40,12.8)),('nakdong',(128.2,36.0),(129.8,34.4))]
if __name__=='__main__':
    rivers=setup()
    for a in areas+extra:
        b=box(a)
        img=base(read(prior/'water.tif',a))
        def point(p):
            return tuple(np.rint((np.array(p)+[312,300])*8-[b.col_off,b.row_off]-.5).astype('i4'))
        for _,_,parts,pier in rivers.gis['roads']:
            for wet,pts in parts+[(0,pier)]:
                if len(pts)>1:cv2.polylines(img,[np.array([point(p) for p in pts])],False,(50,150,245),2)
        for m,pts,_ in rivers.gis['paths'].values():
            cv2.polylines(img,[np.array([point(p) for p in pts])],False,(245,205,70),2)
        for row in rivers.gis['dates']['20810']['sites'].values():cv2.circle(img,point(row[0]),20,(45,80,245),1)
        for row in Path('build/m548/as-mouths.tsv').read_text().splitlines():
            i,x,y,*_=row.split()
            cv2.circle(img,tuple(pix([float(x),float(y)])-np.array([b.col_off,b.row_off]).astype(int)),5,(120,255,150),-1)
        cv2.imwrite(str(root/(a[0]+'.png')),grid(img))
