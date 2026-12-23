"""Extend the terrain survey through the edges of the playable world."""
from common import *
from fetch import tile
import base64,cv2,rasterio
from scipy import ndimage as nd
work=Path('build/m426')
out=work/'public'
out.mkdir(exist_ok=True)
width,height=1872*8,1800*8
def coords(p):return (np.asarray(p)*8).astype(int)[...,::-1]
def centre(ij):return ((np.asarray(ij)[...,::-1]+.5)/8).tolist()
def sheets():
    for i in range(6):
        for j in range(6):
            sub=i in (2,3) and j in (1,2)
            for n in range(4 if sub else 1):
                yield chr(65+i)+str(j+1)+(f'-{n+1}' if sub else ''),[312*i+156*(n%2),300*j+150*(n//2),156 if sub else 312,150 if sub else 300]
def layers(mode='r'):
    return [np.memmap(work/(key+'.raw'),fmt,mode,shape=(height,width))for key,fmt in zip(
        ['height','slope','relief','form','shade','water'],['<i2','<u2','<u2','u1','u1','u1'])]
def mask():
    source=Path('game/map-bridge-banks.js').read_text().split('"')[1]
    code=base64.b64decode(source)
    lengths=[]
    n=shift=0
    for b in code:
        n+=(b&127)<<shift
        if b<128:
            lengths.append(n)
            n=shift=0
        else:shift+=7
    assert sum(lengths)==width*height
    return np.repeat(np.arange(len(lengths),dtype='u1')%2,lengths).reshape(height,width)
def build():
    cv2.setNumThreads(1)
    fields=layers('w+')
    fields[5][:]=mask()
    def decode(x,y):
        b,g,r=cv2.split(cv2.imread(str(B/'dem'/f'{x}-{y}.png')))
        return r.astype('f')*256-32768+g+b.astype('f')/256
    dem=np.vstack([np.hstack([decode(x,y) for x in range(179,231)]) for y in range(tile(50),tile(-10)+1)])
    lat=50-(np.arange(height)+.5)/240
    xx=(((72+(np.arange(width)+.5)/208+180)/360*256-179)*256-.5).astype('f')
    yy=((128*(1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)-tile(50))*256-.5).astype('f')
    for i in range(0,height,400):
        p,q=max(i-24,0),min(i+424,height)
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
        for arr,raw in zip(fields,[block,grade*10,span,kind,np.clip(128+115*(sun-.74),20,171)]):
            arr[i:i+400]=np.rint(raw[i-p:i-p+400])
    with rasterio.open('build/m425/public/national.tif') as src:
        for band,arr in enumerate(fields,1):
            arr[:H,312*8:312*8+W]=src.read(band)
            arr.flush()
    print('grid',width,height,'sheets',len(list(sheets())))
    for k,(x,y,w,h) in [('world',[0,0,1872,1800]),*sheets()]:
        if k in read('build/m425/public/national.json')['tiles']:continue
        box=np.s_[4::8,4::8] if k=='world' else np.s_[y*8:(y+h)*8,x*8:(x+w)*8]
        pack(out/(k+'.bin'),[a[box]for a in fields])
        print('packed',k)
if __name__=='__main__':build()
