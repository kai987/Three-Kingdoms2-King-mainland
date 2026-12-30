"""Continuous world ecological potential at one cell/unit. RESOLVE 2017, CC BY 4.0."""
import csv, hashlib
import cv2, fiona, numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from scipy.ndimage import distance_transform_edt
from rivers import z,out,size
from pathlib import Path

h,w=(d//8 for d in size)
bounds=(60,-10,144,60)
classes={1:'moist',2:'deciduous',3:'pine',4:'broadleaf',5:'pine',6:'taiga',
         7:'savanna',8:'steppe',9:'wet meadow',10:'alpine',11:'tundra',12:'woodland',14:'mangrove'}
codes={312:'salt marsh',314:'thorn',315:'thorn',316:'mangrove',814:'xeric wood',816:'xeric wood',
       818:'riparian wood',834:'xeric wood',824:'desert steppe',825:'desert steppe',
       826:'desert steppe',841:'semi desert',742:'saline meadow',748:'saline meadow'}
def classify(k,b,name):
    if k in codes:return codes[k]
    if b==13:
        if 'semi-desert' in name:return 'semi desert'
        assert 'desert' in name,name
        return 'desert'
    return classes[b]

def survey():
    with Path('build/m506/Ecoregions2017.zip').open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()=='be36d6209e443038d02e309f0447c6e7f2a62f5fe60c605ffe90d064952f2a60'
    byid={}
    polygons=[]
    with fiona.open('build/m506/eco/Ecoregions2017.shp') as src:
        for r in src.filter(bbox=bounds):
            p=r.properties
            k,b=int(p['ECO_ID']),int(p['BIOME_NUM'] or 0)
            if k<=0 or not b:continue
            byid[k]=(p['ECO_NAME'],b,classify(k,b,p['ECO_NAME']))
            polygons.append((r.geometry,k))
    eco=rasterize(polygons,out_shape=(h,w),transform=from_bounds(*bounds,w,h),dtype='uint16')
    eco.tofile(z/'eco.raw')
    nearest=distance_transform_edt(eco==0,return_distances=False,return_indices=True)
    extended=eco[tuple(nearest)]
    layers=['arid','steppe','pine','moist','seasonal','evergreen','thorn','salt','banks','wood','shorewood']
    lut=np.zeros((len(layers),max(byid)+1),'f')
    rows=[]
    counts=np.bincount(eco.ravel(),minlength=lut.shape[1])
    for k,(name,b,c) in sorted(byid.items()):
        sand={'desert':1,'semi desert':.32,'desert steppe':.10}.get(c,0)
        open_land={'steppe':1,'savanna':.55,'alpine':1,'tundra':1,'wet meadow':.55,
            'saline meadow':.70,'semi desert':.68,'desert steppe':.9,'salt marsh':1,
            'thorn':.31,'xeric wood':.35}.get(c,0)
        thorn={'thorn':1,'xeric wood':.76,'savanna':.37,'semi desert':.27,'desert steppe':.16}.get(c,0)
        wet=c in ('mangrove','moist')
        tree=c in ('riparian wood','mangrove','xeric wood','woodland')
        lut[:,k]=[sand,open_land,b in (3,5,6) or 'pine forest' in name,wet,
            b==2 or 'Gangetic' in name or 'Terai' in name,(wet or b in (3,5,6)) and 'deciduous' not in name or 'evergreen' in name,
            thorn,c=='salt marsh',c in ('thorn','desert','semi desert','xeric wood','riparian wood','desert steppe'),
            tree or k==295,c=='mangrove']
        if c in ('salt marsh','thorn','xeric wood','riparian wood'):assert not sand
        if counts[k]:rows.append((k,name,b,c,counts[k],sand,open_land,thorn))
    with (out/'ecoregions.tsv').open('w') as f:
        writer=csv.writer(f,delimiter='\t',lineterminator='\n')
        writer.writerow(['eco_id','region','biome','cover','grid_cells','dunes','open','scrub'])
        writer.writerows(rows)
    for name,values in zip(layers,lut):
        sigma=1.6 if name in ('salt','shorewood') else 5.5
        cv2.GaussianBlur(values[extended],(0,0),sigma).tofile(z/(name+'.raw'))
    print('Ecological zones',len(rows),'mapped cells',np.count_nonzero(eco))
    for lon,lat in [(70.8,22.3),(70.3,23.97),(70.92,26.92),(70.8,21.13),(73.72,20.72),(68.86,27.71)]:
        k=eco[int((60-lat)*30),int((lon-60)*26)]
        print(lon,lat,k,byid[k])
if __name__=='__main__':survey()
