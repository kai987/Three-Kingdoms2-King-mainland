"""Survey coordinates are in the national atlas projection. Raster cells are 1/8 unit."""
from common import *
from scipy import ndimage as nd
from skimage.graph import route_through_array
from shapely.geometry import LineString, Point
import rasterio, cv2, fiona

OUT=Path('build/m423/public')
OUT.mkdir(parents=True,exist_ok=True)
cv2.setNumThreads(1)
def project(lon,lat):
    return [round((lon-72)*26,6),round((50-lat)*30,6)]
def sample(p):
    p=np.asarray(p)
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    u=np.linspace(0,arc[-1],int(arc[-1]*40)+2)
    return np.column_stack([np.interp(u,arc,c) for c in p.T])
def cells(arr,p):
    return arr[tuple(ij(p).T)]
def km(p):
    a=np.asarray(p)
    x,y=np.diff(a,axis=0).T
    return float(np.hypot(x*4.28*np.cos(np.radians(50-a[:-1,1]/30)),y*3.7).sum())
def profile(r):
    q=sample(r['p'])
    z=cells(height,q)
    r.update(km=round(km(r['p']),1),peak=int(z.max()),mean=round(float(cells(grade,q).mean()/10),1),
             profile=z[np.linspace(0,len(q)-1,72).astype(int)].tolist())
    r.pop('pass',None)
    if np.ptp(z)>140:r['pass']=q[z.argmax()].round(6).tolist()
def crossings(r):
    p=sample(r['p'])
    mask=cells(wet,p)>0
    changes=np.diff(np.r_[0,mask,0])
    assert not (mask[0] or mask[-1]),r['id']
    r['cross']=[dict(p=p[[i-1,j]].round(6).tolist(),kind='津渡候选' if j-i>=22 else '过水待核')
                for i,j in zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1)) if j-i>=2]
def window(rc,pad):
    lo=np.maximum(rc.min(axis=0)-pad,0)
    hi=np.minimum(rc.max(axis=0)+pad+1,[H,W])
    return lo,tuple(map(slice,lo,hi))
def route(points,mode):
    rc=ij(points)
    lo,box=window(rc,55)
    water=wet[box].astype(bool)
    if mode=='sea':
        cost=np.where(water,1+1/(.5+nd.distance_transform_edt(water)),np.inf)
    else:
        slope=grade[box].astype(float)/100
        cost=1+1.4*slope+2*slope**2+.00065*height[box].clip(min=0)
        cost[water]=np.inf if mode=='dry' else 13
    line=[]
    for a,b in zip(rc,rc[1:]):
        segment,_=route_through_array(cost,a-lo,b-lo,fully_connected=mode=='valley')
        line.extend(segment if not line else segment[1:])
    raw=np.asarray(pt(np.asarray(line)+lo))
    raw[0],raw[-1]=points[0],points[-1]
    if mode=='valley':
        smooth=nd.gaussian_filter1d(raw,1.9,axis=0,mode='nearest')
        fixed=nd.maximum_filter1d(cells(wet,raw),7)>0
        fixed|=cells(wet,smooth)>0
        smooth[fixed]=raw[fixed]
        smooth[0],smooth[-1]=points[0],points[-1]
        raw=smooth
    simplified=LineString(raw).simplify(.022 if mode=='valley' else .012)
    return np.round(simplified.coords,6).tolist()

with rasterio.open(D/'national.tif') as source:
    wet=source.read(6).astype('u1')
    grade=source.read(2)
    height=source.read(1)

def huai():
    lo,box=window(ij([project(119.45,34.19),project(119.63,34.0)]),0)
    sub=wet[box]
    ids,_=nd.label(sub==0)
    removed=[]
    for n,sl in enumerate(nd.find_objects(ids),1):
        if any(t.start==0 or t.stop==size for t,size in zip(sl,sub.shape)):continue
        island=ids==n
        assert island.sum()<=12
        sub[island]=1
        removed.append(int(island.sum()))
    print('Huai mouth isolated components removed',removed)
    assert sorted(removed)==[1,4,5,10]

def hun(end):
    # Follow the modern Hun valley to the lower plain. Leave a bank at the
    # existing survey seat and use the registered junction for the lower reach.
    points=[project(*p) for p in [(123.96,41.876),(123.86,41.859),(123.76,41.82),(123.69,41.798),(123.62,41.786)]]
    with fiona.open('build/m422/HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shp') as data:
        i=40296544
        while i!=40316160:
            f=data[i-40000001]
            assert f.properties['HYRIV_ID']==i
            points.extend(project(x,y) for x,y in f.geometry.coordinates)
            i=f.properties['NEXT_DOWN']
    points.extend([project(122.704,41.30),project(122.681,41.24),end])
    river=np.round(LineString(points).simplify(.045).coords,6).tolist()
    cv2.polylines(wet,[ij(river)[:,::-1].copy().astype('i4')],False,1,5)
    return river

def save_grid():
    with rasterio.open(D/'national.tif') as src:
        with rasterio.open(OUT/'national.tif','w',**src.profile,predictor=2) as dst:
            for n,name in enumerate(src.descriptions,1):
                dst.set_band_description(n,name)
                dst.write(wet if n==6 else src.read(n),n)
    save_tiles()

def save_tiles():
    for k,b in [('overview',[312,0,1248,1200]),*grid()]:
        if k not in ('overview','E1','D2-4'):continue
        x,y,w,h=b
        i,j=ij([x,y])
        arr=wet[i:i+h*8,j:j+w*8]
        if k=='overview':arr=arr[4::8,4::8]
        raw=gzip.decompress((D/(k+'.bin')).read_bytes())
        assert len(raw)==arr.size*9
        if raw[-arr.size:]!=arr.tobytes():
            pack(OUT/(k+'.bin'),[np.frombuffer(raw[:8*arr.size],dtype='u1'),arr])
