"""RESOLVE terrestrial ecoregions, © Dinerstein et al. 2017, CC BY 4.0.
Derive potential canopy mixes on the game grid, not ancient land use.
"""
import csv, hashlib
from pathlib import Path

import cv2
import fiona
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from scipy.ndimage import distance_transform_edt

base = Path('build/m506')
source = base/'Ecoregions2017.zip'
assert hashlib.sha256(source.read_bytes()).hexdigest() == 'be36d6209e443038d02e309f0447c6e7f2a62f5fe60c605ffe90d064952f2a60'
bounds = (72, -10, 144, 50)
w, h = 1872, 1800
transform = from_bounds(*bounds, w*2, h*2)
names, polygons = {}, []
with fiona.open(base/'eco/Ecoregions2017.shp') as f:
    assert f.crs.to_epsg() == 4326
    for feature in f.filter(bbox=bounds):
        props = feature.properties
        k = props['ECO_ID']
        if k <= 0 or not props['BIOME_NUM']: continue
        names[k] = (int(props['BIOME_NUM']),props['ECO_NAME'])
        polygons.append((feature.geometry,k))
grid = rasterize(polygons, out_shape=(2*h,2*w), transform=transform, dtype='uint16')
del polygons
# Fill narrow survey/modern coastal discrepancies from nearest terrestrial
# cell before smoothing. Off-shore pixels are masked by the game's water.
indices = distance_transform_edt(grid==0, return_indices=True, return_distances=False)
eco = grid[tuple(indices)]
assert eco.min()>0
ids,counts = np.unique(grid[grid>0],return_counts=True)
print('Overlapping terrestrial ecoregions',len(ids),'biomes',len(set(names[i][0] for i in ids)))
with (base/'ecoregions.tsv').open('w') as f:
    out = csv.writer(f,delimiter='\t',lineterminator='\n')
    out.writerow(['eco_id','half_unit_cells','biome','name'])
    for i,n in zip(ids,counts): out.writerow([i,n,*names[i]])
# The coarse modern polygon places part of northern Hainan in region
# 268 across the strait. Respect the island in the surveyed coastline.
shore = np.memmap(base/'shore.raw','<i2','r',shape=(h*8,w*8))
_,land = cv2.connectedComponents((shore[2::4,2::4]<0).astype('u1'))
island = land==land[1802,1994]
assert land[1802,1994] and 7000<island.sum()<12000 and np.any(eco[island]==232)
print('Hainan island cells',int(island.sum()),'before',np.unique(eco[island],return_counts=True))
eco[island]=232
def mask(key, test):
    lut = np.zeros(eco.max()+1,'f4')
    for k in ids: lut[k] = test(*names[k])
    plane = cv2.resize(lut[eco],(w,h),interpolation=cv2.INTER_AREA)
    band = cv2.GaussianBlur(plane,(41,41),5.5,borderType=cv2.BORDER_REPLICATE).clip(0,1)
    assert np.isfinite(band).all()
    band.astype('<f4').tofile(base/(key+'.raw'))
    return band
arid=mask('arid',lambda b,n:b==13)
steppe=mask('steppe',lambda b,n:b in (7,8,9,10,11) or 'desert steppe' in n)
pine=mask('pine',lambda b,n:b in (3,5,6) or 'pine forest' in n)
moist=mask('moist',lambda b,n:b in (1,14))
sal=mask('seasonal',lambda b,n:b==2 or 'Gangetic' in n or 'Terai' in n)
ever=mask('evergreen',lambda b,n:(b in (1,3,5,6,14) and 'deciduous' not in n) or 'evergreen' in n)
for x,y in [(997,901),(1100,580),(603,200),(840,85),(363,728),(1135,325),(350,430),(625,595)]:
    key=eco[2*y,2*x]
    print(x,y,key,*names[key],*[round(float(p[y,x]),3) for p in [arid,steppe,pine,moist,sal,ever]])
assert eco[1802,1994]==232 and moist[901,997]>.95
assert arid.max()>.99 and steppe.max()>.99 and pine.max()>.99 and sal.max()>.99
