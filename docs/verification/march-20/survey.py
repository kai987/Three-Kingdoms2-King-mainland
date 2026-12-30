"""Sample existing campaign routes using the pinned Map 2.17 Terrarium tiles."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.ndimage import map_coordinates

sys.path[:0]=['game','source']
from geographic_grid import read, png_pixels, SOURCE
from remake.plateau_march import HEIGHTS
from remake.world_campaign import ROUTES, SITES, PLATEAU, km

cache=Path('build/march20')
tiles=dict()
checks={name:digest for digest,name in (s.split() for s in (SOURCE/'extent-tiles.sha256').read_text().splitlines())}

def metres(lon,lat):
    u=(lon+180)*64/360
    v=(1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)*32
    x,y=int(u),int(v)
    if (x,y) not in tiles:
        name=f'{x}-{y}.png'
        url=f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/6/{x}/{y}.png'
        path=read(cache,'tiles/'+name,url,checks[name],'--fetch' in sys.argv)
        _,raw=png_pixels(path.read_bytes(),(256,256))
        rgb=np.frombuffer(raw,dtype=np.uint8).reshape(256,256,4).astype(float)
        tiles[x,y]=rgb[:,:,0]*256+rgb[:,:,1]+rgb[:,:,2]/256-32768
    return map_coordinates(tiles[x,y],[[256*(v-y)-.5],[256*(u-x)-.5]],order=1,mode='nearest')[0]

coords=json.loads(Path('game/data/campaigns/208-10.json').read_text())['city_coordinates']
coords.update({k:v[3:5] for k,v in SITES.items()})
for a,b,kind,via in ROUTES:
    if not PLATEAU.intersection([a,b]):
        continue
    points=np.array([coords[a],*via,coords[b]])
    dist=np.cumsum([0]+[km(p,q) for p,q in zip(points,points[1:])])
    samples=np.linspace(0,dist[-1],101)
    heights=[metres(*p) for p in zip(*(np.interp(samples,dist,col) for col in points.T))]
    profile=tuple(round(np.median(heights[j:j+11])) for j in range(0,100,10))
    print(a,b,*profile)
    assert profile==HEIGHTS[f'{a}:{b}:land']
