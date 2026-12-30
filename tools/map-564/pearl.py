"""Rebuild the derived Guangxin crossing and downstream passage from the previous survey."""
import json, math, shutil, subprocess, sys
from copy import deepcopy
from pathlib import Path
import cv2
import numpy as np
import rasterio
from rasterio.windows import Window
from scipy.interpolate import PchipInterpolator

cv2.setNumThreads(1)
base='6e28299c99c322741d82c4edc806790c200cc09e'
b=Path('build/m564')
out=Path('docs/verification/map-564')
source=Path('game/map-gis-data.js')
head,body=subprocess.check_output(['git','show',base+':'+str(source)]).decode().split('GameGISData=')
gis=json.loads(body.strip(';\n'))
key='611,793:737,796'
path=gis['paths'][key][1]
# Pre-5.64 surveys keep the old voyage and price as an inseparable pair.
gis['priorGuangxin']={key:deepcopy(gis['paths'][key])}
assert len(path)==80 and path[61]==[1049.568,807.799]
# A narrow bridge with a stone deck remains the same crossing, below the
# 1.1-unit ferry threshold. Flare both entrances under the old approaches.
ox,oy=1018,790
u,v=(ox+312)*8,(oy+300)*8
with rasterio.open('docs/verification/map-554/water.tif') as f:
    window=Window(u,v,60*8,25*8)
    prior=f.read(1,window=window)
    shape=f.shape
    transform=f.window_transform(window)
def at(p):
    x,y=p
    return math.floor((y-oy)*8),math.floor((x-ox)*8)
assert not prior[at((1040,806))]
wet=prior.copy()
for i in range(8*5,8*9):
    x=ox+(i+.5)/8
    half=.5+min(.75,.19*(x-1024.68)**2)
    mid=797.875-.065*(x-1024.68)**2
    wet[abs(oy+(np.arange(len(wet))+.5)/8-mid)<half,i]=1
assert min(sum(wet[52:72,i]) for i in range(40,72))>=8
assert not wet[at([1023.9375,796.3125])]
print('extra wet cells',int(wet.sum()-prior.sum()))
with rasterio.open(out/'guangxin.tif','w',driver='GTiff',height=len(wet),width=wet.shape[1],
                   count=1,dtype='uint8',transform=transform,crs='EPSG:4326',compress='DEFLATE') as dst:
    dst.write(wet,1)
# Keep the exact centreline. Intersect it with the two new bank rows.
for i in (16,17,20):
    a,span,c=gis['roads'][i][2][:3]
    assert span[0]==1 and len(span[1])==2
    start,end=span[1]
    def bank(y):
        return [round(start[0]+(end[0]-start[0])*(y-start[1])/(end[1]-start[1]),8),y]
    north,south=bank(797.375),bank(798.375)
    # The approach curves in the final fraction before the bridge.
    ps=a[1]
    p,q=next((p,q) for p,q in zip(ps,ps[1:]) if p[1]<north[1]<=q[1])
    north[0]=round(p[0]+(q[0]-p[0])*(north[1]-p[1])/(q[1]-p[1]),8)
    a[1]=ps[:ps.index(p)+1]+[north]
    span[1]=[north,*ps[ps.index(p)+1:],end,south]
    c[1][0]=south
    assert math.dist(north,south)<1.1
# Keep the two end berths, fit through measured centre points and rejoin
# the old downstream fairway after the bend. No synthetic city shortcut.
knots=np.array([path[0],[1023.44,797.21],[1024.22,797.78],[1024.83,797.875],
    [1026.25,797.62],[1027.55,797.06],[1031.0,793.89],[1033.6,793.23],
    [1035.9,793.95],[1038.45,795.79],[1040.2,798.08],[1042.38,801.69],
    [1044.34,804.13],[1046.13,806.04],[1047.73,807.44],path[61],path[62]])
ts=np.r_[0,np.cumsum(np.linalg.norm(np.diff(knots,axis=0),axis=1))]
ps=np.round(PchipInterpolator(ts,knots)(np.linspace(0,ts[-2],62)),3).tolist()+path[62:]
for p,q in zip(ps,ps[1:]):
    for a in np.linspace(p,q,math.ceil(math.dist(p,q)*32)+1):
        assert wet[at(a)],a
path[:]=ps
source.write_text(head+'GameGISData='+json.dumps(gis,separators=(',',':'),ensure_ascii=False)+';\n')
print('new crossing',north,south,'channel vertices',len(path))
if '--draw' not in sys.argv:sys.exit()
shutil.copyfile('build/m554/shore.raw',b/'shore.raw')
field=np.memmap(b/'shore.raw','<i2','r+',shape=shape)
y,x=np.where(prior!=wet)
y,x=y+v,x+u
y0,y1=y.min()-306,y.max()+307
x0,x1=x.min()-306,x.max()+307
m=(field[y0-300:y1+300,x0-300:x1+300]>0).astype('u1')
m[y-y0+300,x-x0+300]=1
d=cv2.distanceTransform(m,cv2.DIST_L2,5)-cv2.distanceTransform(1-m,cv2.DIST_L2,5)
z=cv2.GaussianBlur(np.clip(d,-290,290),(9,9),1.1)
new=np.rint(np.where(m,np.maximum(.23,z),np.minimum(-.23,z))*8).astype('<i2')[300:-300,300:-300]
prev=field[y0:y1,x0:x1]
yy,xx=np.where(new!=prev)
assert np.count_nonzero((prev>0)!=(new>0))==len(y)
panels={(j+y0+dy)//1200*14+(i+x0+dx)//1248 for j,i in zip(yy,xx) for dx in (-3,3) for dy in (-3,3)}
assert panels=={106},panels
field[y0:y1,x0:x1]=new
field.flush()
for s in ['spring','summer','autumn','winter']:(b/s).mkdir(exist_ok=True)
for file in ('survey.h','draw.cpp'):
    (b/file).write_text((Path('build/m554')/file).read_text().replace('build/m554/',str(b)+'/'))
subprocess.run(['clang++','-std=c++17','-O3','-ffp-contract=off','-Itools/map-512','-Itools/map-548',
                '-Itools/map-553',str(b/'draw.cpp'),'-o',str(b/'draw')],check=True)
subprocess.run([str(b/'draw'),'106'],check=True)
