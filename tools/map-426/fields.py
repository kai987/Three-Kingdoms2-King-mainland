"""National survey rasters registered to the 312 by 300 game grid."""
from atlas import *
W,H=width,height
origin=np.zeros(2)
import cv2,rasterio
from scipy import ndimage as nd
from collections import Counter
cv2.setNumThreads(1)
work=Path('build/m426')
work.mkdir(parents=True,exist_ok=True)
db=read(out/'world.json')
road=np.full((H,W),255,'u1')
town=road.copy()
def mark(points,img=road):
    q=np.rint((np.array(points)-origin)*8-.5).astype('i4')
    cv2.polylines(img,[q],False,0,1)
for r in db['roads']:
    mark(r['p'])
    if 'pier'in r:mark(r['pier'])
for v in db['studies'].values():
    if v.get('ends'):
        for link in v['links']:mark(link['points'])
for r in db['paths'].values():
    if r['kind']=='canal':mark(r['p'])
for v in db['ports'].values():cv2.circle(town,tuple(coords(v['bank'])[::-1 ]),6,0,-1)
seats={tuple(q['xy'])for e in db['epochs'] for q in e['active'].values()}
for p in seats:cv2.ellipse(town,tuple(coords(p)[::-1]),(22,14),0,0,360,0,-1)
def distance(field):return cv2.distanceTransform(field,cv2.DIST_L2,5).clip(0,255).astype('u1')
print('road centre pixels',np.count_nonzero(road==0),'distinct seat points',len(seats),flush=True)
lane=distance(road)
del road
sites=distance(town)
del town
heights,_,ridges,_,light,mask=layers()
wet=(mask==1).astype('u1')
assert not np.any(wet[tuple(coords(list(seats)).T)])
depth=distance(wet)
dry=distance(1-wet)
# Two frequencies keep valleys legible after shrinking the overview.
def blur(a,sigma):
    return cv2.GaussianBlur(a.astype('f'),(0,0),sigma)
rise=blur(heights,4)
lighting=np.clip(128-np.gradient(rise,axis=1)*1.35-np.gradient(rise,axis=0)*1.85+(light.astype('f')-128)*1.5,45,226).astype('u1')
relief=np.clip(blur(ridges,7)*.52,0,255).astype('u1')
high=np.clip(rise/20,0,255).astype('u1')
for i in range(6):
    for j in range(6):
        ix=np.clip(np.arange(-1,2497)+2496*i,0,W-1)
        iy=np.clip(np.arange(-1,2401)+2400*j,0,H-1)
        loc=np.ix_(iy,ix)
        with (work/f'{i}-{j}.bin').open('wb')as f:
            for b in [depth,dry,relief,high,lighting,lane,sites]:b[loc].tofile(f)
print('tiles',36,'wet',int(wet.sum()),'road clear band',int(np.sum((lane<=4)&(wet==0))))
