"""EPSG:4326 raster catalogue. Separate the 206 Xin cutting from permanent water."""
from common import *
import cv2,rasterio
from rasterio.transform import from_origin
arrays=[np.memmap(B/(name+'.raw'),fmt,'c',shape=(H,W)) for name,fmt in zip(
    ['height','slope','relief','form','shade','shore'],['<i2','<u2','<u2','u1','u1','u1'])]
wet=arrays[-1]
p=a['lanes'][a['xinhe']['route'][1]]
mask=np.zeros((H,W),'u1')
cv2.polylines(mask,[ij(p)[:,::-1].copy().astype('i4')],False,1,14)
base=np.memmap(B/'water.bin','u1','r',shape=(H,W))
wet[(mask==1)&(wet==1)&(base==0)]=2
pack(D/'overview.bin',[arr[4::8,4::8] for arr in arrays])
for k,(x,y,w,h) in grid():
    if k not in ('D2-2','D3-3'):continue
    i,j=ij([x,y])
    pack(D/(k+'.bin'),[arr[i:i+h*S,j:j+w*S] for arr in arrays])
with rasterio.open(D/'national.tif','w',driver='GTiff',width=W,height=H,count=6,dtype='int16',
                   crs='EPSG:4326',transform=from_origin(84,50,1/208,1/240),
                   tiled=True,compress='deflate',predictor=2,interleave='band') as dst:
    for i,(arr,name) in enumerate(zip(arrays,['modern_m','decidegrees','local_range_m','form','shade','water_2_xin']),1):
        dst.set_band_description(i,name)
        dst.write(arr.astype('i2'),i)
print('raster',W,H,'Xin cells',int((wet==2).sum()))
