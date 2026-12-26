"""Build a dated game raster. The water and drawing inputs from earlier releases are immutable."""
from areas import *
import csv
from scipy.interpolate import CubicSpline
from shapely.geometry import mapping, LineString
r=setup()
controls=json.loads(Path('tools/map-554/channels.json').read_text())
locks=r.protect()
art=np.memmap('build/m548/shore.raw','<i2','r',shape=r.size)
edits=[]
records=[]
def lookup(field,a,pt):
    x,y=pix(pt)-pix(a[1])
    iy,ix=np.where(field>0)
    k=np.argmin((ix-x)**2+(iy-y)**2)
    assert np.hypot(ix[k]-x,iy[k]-y)<=25
    return (int(ix[k]),int(iy[k]))
def reaches(field,src,dst):
    trial=field.copy()
    cv2.floodFill(trial,None,src,2,flags=4)
    return trial[dst[1],dst[0]]==2
def compute(a):
    name=a[0]
    b=box(a)
    origin=pix(a[1])
    wet=read(prior/'water.tif',a)
    lock=locks[b.toslices()]
    before=wet.copy()
    start,goal=[lookup(wet,a,p) for p in a[3:]]
    assert not reaches(wet,start,goal)
    diagram=base(wet)
    diagram[(lock==1)&(wet==0)]=[60,85,135]
    for key,pts in controls[name].items():
        pts=np.asarray(pts,float)
        d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts[:,:2],axis=0),axis=1))]
        steps=np.linspace(0,d[-1],int(d[-1]*3)+1)
        xy=CubicSpline(d,pts[:,:2],bc_type='natural')(steps)
        radii=np.interp(steps,d,pts[:,2])
        cover=np.zeros_like(wet)
        for p,width in zip(xy,radii):
            cv2.circle(cover,tuple(np.rint(p*16).astype('i4')),round(width*16),1,-1,shift=4)
        changed=(cover>0)&(wet==0)
        print(name,key,int(changed.sum()),'locked',int(lock[changed].sum()),'at ends', *[int(wet[int(y),int(x)]) for x,y,_ in pts[[0,-1]]])
        dry=(lock>0)&(wet==0)
        cover[dry]=0
        wet|=cover
        diagram[changed&~dry]=[172,173,42]
        diagram[changed&dry]=[25,40,205]
        ll=(xy+origin+.5)/[208,-240]+[60,60]
        records.append(dict(type='Feature',geometry=mapping(LineString(ll).simplify(.001)),
            properties=dict(area=name,reach=key,model='inferred game channel',width0=pts[0,2]/4,width1=pts[-1,2]/4)))
    cv2.imwrite(str(root/(name+'-plan.png')),diagram)
    print('reaches',name,start,goal,reaches(wet,start,goal))
    with (root/'probes.tsv').open('a') as f:
        print(name,*start,*goal,sep='\t',file=f)
    assert reaches(wet,start,goal)
    for key,pts in controls[name].items():
        for x,y,_ in pts:
            assert wet[y,x] and reaches(wet,(x,y),goal),(key,x,y)
    assert not (lock & (before^wet)).any()
    edits.append((b,before,wet))

def terrain():
    # Recompute the clipped signed distance with the 5.48 smoothing kernel.
    # Changes beyond the 290-sample cutoff cannot affect the field.
    import shutil
    target=root/'shore.raw'
    shutil.copyfile('build/m548/shore.raw',target)
    field=np.memmap(target,'<i2','r+',shape=r.size)
    panels=set()
    for b,before,wet in edits:
        y,x=np.where(before!=wet)
        i,j=b.col_off,b.row_off
        y0,y1=y.min()+j-306,y.max()+j+307
        x0,x1=x.min()+i-306,x.max()+i+307
        sl=np.s_[y0-300:y1+300,x0-300:x1+300]
        m=(art[sl]>0).astype('u1')
        m[y+j-y0+300,x+i-x0+300]=wet[y,x]
        dist=cv2.distanceTransform(m,cv2.DIST_L2,5)-cv2.distanceTransform(1-m,cv2.DIST_L2,5)
        smooth=cv2.GaussianBlur(np.clip(dist,-290,290),(9,9),1.1)
        adjusted=np.rint(np.where(m,np.maximum(.23,smooth),np.minimum(-.23,smooth))*8).astype('<i2')[300:-300,300:-300]
        prev=art[y0:y1,x0:x1]
        yy,xx=np.where(adjusted!=prev)
        assert yy.min()>0 and xx.min()>0 and yy.max()<len(prev)-1 and xx.max()<prev.shape[1]-1
        field[y0:y1,x0:x1]=adjusted
        assert np.array_equal(field[b.toslices()]>0,wet)
        for dy in (-3,3):
            for dx in (-3,3):
                panels.update(np.unique((yy+y0+dy)//1200*14+(xx+x0+dx)//1248).tolist())
    field.flush()
    print('panels',sorted(panels))
    (root/'panels.txt').write_text(' '.join(map(str,sorted(panels)))+'\n')
    with rasterio.open(prior/'water.tif') as src,rasterio.open(out/'water.tif','w',**src.profile) as dest:
        dest.update_tags(MAP_VERSION='5.54',description='1 = playable water, 0 = land')
        for _,window in src.block_windows(1):
            sl=window.toslices()
            assert np.array_equal(src.read(1,window=window),art[sl]>0)
            dest.write((field[sl]>0).astype('u1'),1,window=window)
    (out/'channels.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=records),separators=(',',':'))+'\n')
(root/'probes.tsv').write_text('area\tstartX\tstartY\tgoalX\tgoalY\n')
for area in areas:compute(area)
if '--build' in sys.argv:terrain()
