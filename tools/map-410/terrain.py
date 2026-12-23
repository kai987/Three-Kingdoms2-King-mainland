"""Build a local planning grid, never modifying the campaign or art."""
from pathlib import Path
import gzip
import hashlib
import json
import numpy as np
import rasterio
from rasterio.transform import from_origin
from scipy import ndimage as nd

B = Path('build/m410')
OUT = B/'public'
DOC = Path('docs/verification/map-410')
NOTICE = ('produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH '
          '2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.')
LABELS = ['游戏水面','平地','缓坡','丘陵','山地','山脊候选','谷地候选']
W, H = 2160, 1800
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read_tile(buf,locks,stats,i,j,name,path):
    assert sha(path)==locks[name], name
    with rasterio.open(path) as src:
        assert src.crs.to_epsg()==4326 and src.shape==(3600,3600) and src.count==1
        assert src.tags()['AREA_OR_POINT']=='Point'
        expect = from_origin(114+j-.5/3600,40-i+.5/3600,1/3600,1/3600)
        assert src.transform.almost_equals(expect,precision=1e-10)
        a = src.read(1, masked=True)
        assert not np.ma.is_masked(a) and np.isfinite(a).all()
        assert -500 < a.min() <= a.max() < 9000
        buf[:3600,j*3600:(j+1)*3600] = a
        stats.append([name,float(a.min()),float(a.max())])

def mosaic():
    locks = json.loads((DOC/'tiles.json').read_text())
    assert len(locks)==29
    mask = np.fromfile(B/'banks.raw','u1').reshape(1200,1248)
    assert mask[240:480,1040:1248].all()
    # PixelIsPoint. AWS already omits the duplicated east and south posts.
    # Build in strips, sharing the border samples across all internal seams.
    out = np.empty((H,W),np.float32)
    buf = np.empty((3601,W*10+1),np.float32)
    stats = []
    for i in range(5):
        for j in range(6):
            name = f'Copernicus_DSM_COG_10_N{39-i:02}_00_E{114+j:03}_00_DEM'
            path = B/'raw'/(name+'.tif')
            if (i,j)==(1,5):
                assert name not in locks
                buf[:3600,j*3600:(j+1)*3600] = 0
                stats.append([name,None,None])
            else:
                read_tile(buf,locks,stats,i,j,name,path)
            if i==0 and j==5:
                buf[3600,j*3600:(j+1)*3600] = 0
                continue
            if i<4:
                below = B/'raw'/(name.replace('N'+str(39-i),'N'+str(38-i))+'.tif')
                with rasterio.open(below) as src:
                    buf[3600,j*3600:(j+1)*3600] = src.read(1,window=((0,1),(0,3600)))[0]
        if i==4:
            buf[-1,:-1] = buf[-2,:-1]
        buf[:,-1] = buf[:,-2]
        # Integrate 10x10 square seconds with half-weight perimeter posts.
        rows = buf[:,:-1].reshape(3601,W,10).sum(2,dtype='float64') + .5*np.diff(buf[:,::10],axis=1)
        out[i*360:(i+1)*360] = (rows[:-1].reshape(360,10,W).sum(1)+.5*np.diff(rows[::10],axis=0))/100
        print('strip',i+1,flush=True)
    return out,stats

def spacing(lat):
    # WGS84 meridional and prime-vertical radii at each row centre.
    phi = np.deg2rad(lat)
    e2 = .00669437999014
    d = 1-e2*np.sin(phi)**2
    step = 6378137*np.pi/(180*360)
    return step*np.cos(phi)/np.sqrt(d), step*(1-e2)/d**1.5

def gradients(z,dx,dy):
    down,east = np.gradient(z)
    gx,gy = east/dx, down/dy
    return gx,gy,np.rad2deg(np.arctan(np.hypot(gx,gy)))

def classify(z,wet):
    lat = 40-(np.arange(H)[:,None]+.5)/360
    dx,dy = spacing(lat)
    gx,gy,slope = gradients(z,dx,dy)
    # Local range, then a multi-km relative position test. These are
    # hypotheses for review, not mapped passes or surveying categories.
    relief = nd.maximum_filter(z,size=(11,13))-nd.minimum_filter(z,size=(11,13))
    tpi = z-nd.gaussian_filter(z,(5,6))
    form = np.ones(z.shape,'u1')
    form[(relief>=30)|(slope>=2)] = 2
    form[(relief>=90)|(slope>=5)] = 3
    form[(relief>=250)|(slope>=15)] = 4
    cut = np.maximum(35,relief*.22)
    form[(relief>=90)&(tpi>cut)] = 5
    form[(relief>=90)&(tpi< -cut)] = 6
    form[wet] = 0
    strength = 4
    sun = (.74 + .475*strength*(gx+gy))/np.sqrt(1+strength**2*(gx**2+gy**2))
    shade = np.clip(np.rint(128+115*(sun-.74)),20,171).astype('u1')
    return slope.astype('f4'),relief,form,shade

def write_tiff(name,arrays,dtype):
    h,w = next(iter(arrays.values())).shape
    with rasterio.open(OUT/name,'w',driver='GTiff',height=h,width=w,count=len(arrays),dtype=dtype,
                       crs='EPSG:4326',transform=from_origin(114,40,6/w,5/h),compress='deflate',
                       predictor=3 if dtype=='float32' else 2,tiled=True) as target:
        for index,(key,val) in enumerate(arrays.items(),1):
            target.write(val,index)
            target.set_band_description(index,key)
        target.update_tags(source=NOTICE,classes=json.dumps(LABELS,ensure_ascii=False))

def main():
    z,tiles = mosaic()
    mask = np.fromfile(B/'banks.raw','u1').reshape(1200,1248)
    wet = mask[np.ix_(((np.arange(H)+.5)*1200/H).astype(int),((np.arange(W)+.5)*1248/W).astype(int))]>0
    slope,relief,form,shade = classify(z,wet)
    assert not np.any(form[wet]) and np.all(form[~wet]>0)
    assert slope.max()<90 and np.isfinite(slope).all() and relief.min()>=0
    write_tiff('d22-terrain.tif',{'modern_surface_m':z,'regional_slope_deg':slope,'local_range_m':relief},'float32')
    write_tiff('d22-forms.tif',{'preliminary_landform_id':form},'uint8')
    write_tiff('d22-water.tif',{'game_water_208':mask},'uint8')
    # Planar binary for Canvas. Keep the registered 8x chart mask at
    # its original resolution, including narrow water crossings.
    layers = [np.rint(z).astype('<i2'),np.rint(relief).astype('<u2'),
              np.rint(slope*10).astype('<u2'),form,shade,mask]
    binary = b''.join(a.tobytes() for a in layers)
    (OUT/'layers.bin').write_bytes(gzip.compress(binary,compresslevel=6,mtime=0))
    stats = dict(source=NOTICE,tiles=tiles,posts=29*3600**2,cells=z.size,
                 grid=[W,H],elevation_m=[float(z.min()),float(z.max())],
                 max_slope_deg=float(slope.max()),water_pixels=int(mask.sum()),
                 forms=dict(zip(LABELS,map(int,np.bincount(form.ravel())))),
                 grid_sha256=hashlib.sha256(binary).hexdigest())
    print({k:v for k,v in stats.items() if k!='tiles'})
    (B/'stats.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':
    main()
