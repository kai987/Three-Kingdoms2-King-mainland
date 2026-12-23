"""Compile continuous EQC terrain first, then cut tiles without edge padding."""
from common import *
import sys,cv2
from scipy import ndimage as nd
from fetch import tile
sys.path.insert(0,'game')
from river_widths import river_art
cv2.setNumThreads(1)
assert (B/'tiles.sha256').read_bytes()==Path('docs/verification/map-421/tiles.sha256').read_bytes()
def decode(x,y):
    b,g,r=cv2.split(cv2.imread(str(B/'dem'/f'{x}-{y}.png')))
    return r.astype('f4')*256-32768+g+b.astype('f4')/256
dem=np.vstack([np.hstack([decode(x,y) for x in range(187,222)]) for y in range(tile(50),tile(10)+1)])
lat=50-(np.arange(H)+.5)/240
xx=(((84+(np.arange(W)+.5)/208+180)/360*256-187)*256-.5).astype('f4')
yy=((128*(1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)-tile(50))*256-.5).astype('f4')
def layer(name,fmt='u1'):
    return np.memmap(B/(name+'.raw'),mode='w+',dtype=fmt,shape=(H,W))
z,slope,relief,form,shade,wet=arrays=[layer('height','<i2'),layer('slope','<u2'),layer('relief','<u2'),layer('form'),layer('shade'),layer('wet')]
wet[:]=np.fromfile(B/'water.bin','u1').reshape(H,W)
for i in range(0,H,400):
    p,q=max(i-24,0),min(i+424,H)
    block=cv2.remap(dem,*np.meshgrid(xx,yy[p:q]),cv2.INTER_LINEAR)
    gy,gx=np.gradient(block)
    gx/=111320*np.cos(np.radians(lat[p:q,None]))/208
    gy/=111100/240
    grade=np.degrees(np.arctan(np.hypot(gx,gy)))
    span=nd.maximum_filter(block,7)-nd.minimum_filter(block,7)
    tpi=block-nd.gaussian_filter(block,3)
    cut=np.maximum(35,span*.22)
    kind=np.select([(span>=90)&(tpi>cut),(span>=90)&(tpi< -cut),(span>=250)|(grade>=15),(span>=90)|(grade>=5),(span>=30)|(grade>=2)],[5,6,4,3,2],1)
    sun=(.74+1.9*(gx+gy))/np.sqrt(1+16*(gx**2+gy**2))
    for arr,raw in zip(arrays,[block,grade*10,span,kind,np.clip(128+115*(sun-.74),20,171)]):
        arr[i:i+400]=np.rint(raw[i-p:i-p+400])
for k,d in a['sheets'].items():
    i,j=ij(d['origin'])
    w,h=d['width'],d['height']
    buf=gzip.decompress(Path(f'build/m416/public/{k}.bin').read_bytes())
    assert len(buf)==10*w*h
    for arr,off in zip(arrays,[0,2,7,9,4,6]):
        arr[i:i+h,j:j+w]=np.frombuffer(buf,arr.dtype,w*h,off*w*h).reshape(h,w)
for arr in arrays:
    arr.flush()
for k,(x,y,w,h) in grid():
    i,j=ij([x,y])
    pack(D/(k+'.bin'),[arr[i:i+h*S,j:j+w*S] for arr in arrays])

rows=river_art(B,True)[0]['lines']
assert len(rows)==220
save(B/'hydro.json',rows)
print('tiles',len(list(grid())),'terrain',W,H,'water',int(wet.sum()),'courses',len(rows))
