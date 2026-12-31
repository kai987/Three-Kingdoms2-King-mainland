"""Render four seasons using the unchanged landscape pipeline and new water mask."""
from pathlib import Path
import shutil, subprocess, json
import rasterio
import numpy as np
import cv2
from delta import WORK,SITE,X,Y,W,H,water
BOX = rasterio.windows.Window((X+312)*8,(Y+300)*8,W*8,H*8)
def render(old,wet,*,box=BOX,work=WORK,allowed={105,106,107,119,120,121}):
    # Reconstruct the signed distance field independently of roads.
    with rasterio.open('docs/verification/map-554/water.tif') as src:
        shape=src.shape
    shutil.copyfile('build/m554/shore.raw',work/'shore.raw')
    field=np.memmap(work/'shore.raw','<i2','r+',shape=shape)
    y,x=np.where(old!=wet)
    y,x=y+box.row_off,x+box.col_off
    values=wet[y-box.row_off,x-box.col_off]
    y0,y1=y.min()-306,y.max()+307
    x0,x1=x.min()-306,x.max()+307
    m=(field[y0-300:y1+300,x0-300:x1+300]>0).astype('u1')
    m[y-y0+300,x-x0+300]=values
    d=cv2.distanceTransform(m,cv2.DIST_L2,5)-cv2.distanceTransform(1-m,cv2.DIST_L2,5)
    smooth=cv2.GaussianBlur(np.clip(d,-290,290),(9,9),1.1)
    fresh=np.rint(np.where(m,np.maximum(.23,smooth),np.minimum(-.23,smooth))*8).astype('<i2')[300:-300,300:-300]
    prev=field[y0:y1,x0:x1]
    # Keep the old far field outside the renderer 98-pixel riparian band.
    far=(fresh < -512) & (prev < -512)
    fresh[far]=prev[far]
    yy,xx=np.where(fresh!=prev)
    assert np.count_nonzero((prev>0)!=(fresh>0))==len(y)
    panels={(j+y0+dy)//1200*14+(i+x0+dx)//1248 for j,i in zip(yy,xx) for dx in (-3,3) for dy in (-3,3)}
    print("updated shore samples",len(yy))
    print("panels", panels)
    assert panels <= allowed, panels
    (work/"panels.json").write_text(json.dumps(sorted(map(int, panels))))
    prev[:]=fresh
    field.flush()
    for s in ('spring','summer','autumn','winter'):
        (work/s).mkdir(exist_ok=True)
    for file in ('survey.h','draw.cpp'):
        (work/file).write_text((Path('build/m554')/file).read_text().replace('build/m554/',str(work)+'/'))
    subprocess.run(['clang++','-std=c++17','-O3','-ffp-contract=off','-Itools/map-512','-Itools/map-548',
                    '-Itools/map-553',str(work/'draw.cpp'),'-o',str(work/'draw')],check=True)
    subprocess.run([str(work/'draw'),*map(str,sorted(panels))],check=True)



if __name__=='__main__':
    with rasterio.open(SITE) as f:
        render(water(X,Y,W,H),f.read(1))
