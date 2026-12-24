"""Generate a survey background from numeric elevation tiles. No modern borders."""
from pathlib import Path
import cv2, numpy as np
import fiona,rasterio.features
from rasterio.transform import from_bounds
from fetch import west,east,north,south,base,cache
out=Path('docs/verification/map-507/atlas')
W,H=4368,4200
bounds=(60,-10,144,60)
aff=from_bounds(*bounds,W,H)
def vectors(source,limit=20):
    with fiona.open('zip://'+str((cache/(source+'.zip')).resolve())) as f:
        assert f.crs.to_epsg()==4326
        return rasterio.features.rasterize(((feat.geometry,1)for feat in f.filter(bbox=bounds)
           if (feat.properties['scalerank'] or 0)<=limit),out_shape=(H,W),transform=aff,dtype='uint8')
def height(i,j):
    b,g,r=cv2.split(cv2.imread(str(cache/f'{i}-{j}.png')))
    return r.astype('f')*256-32768+g+b.astype('f')/256
def build():
    z=np.vstack([np.hstack([height(i,j) for i in range(west,east+1)]) for j in range(north,south+1)])
    lat=60-(np.arange(H)+.5)/60
    xx=((60+(np.arange(W)+.5)/52+180)*64/360-west)*256-.5
    yy=(32*(1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)-north)*256-.5
    dem=cv2.remap(z,*np.meshgrid(xx.astype('f'),yy.astype('f')),cv2.INTER_LINEAR)
    land=vectors('land').astype(bool)&~vectors('lakes').astype(bool)
    dem.round().astype('<i2').tofile(base/'height.bin')
    land.tofile(base/'dry.bin')
    dy,dx=np.gradient(cv2.GaussianBlur(dem,(3,3),.75))
    light=np.clip((dy+dx)*.13,-38,28)
    palette=np.array([[101,141,105],[153,169,115],[193,180,126],[171,144,99],[118,102,83],[172,159,139],[224,222,208],[254,249,226]])
    result=np.empty((H,W,3),np.uint8)
    for i in range(3):
        band=np.interp(dem,[-50,350,900,1400,2100,3400,4900,6200],palette[:,i])
        result[:,:,i]=np.clip(band+light,0,255)
    result[~land]=[39,94,111]
    result[vectors('rivers_lake_centerlines',6).astype(bool)&land]=[52,113,130]
    assert cv2.imwrite(str(out/'relief.webp'),result[:,:,::-1],[cv2.IMWRITE_WEBP_QUALITY,90])
    print('Terrain',W,H,'dry cells',int(land.sum()))
if __name__=='__main__':build()
