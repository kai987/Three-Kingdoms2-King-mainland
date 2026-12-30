"""Compile world-grid catchments. GIS sources are 5.07 elevations and 5.10 water and ranges."""
from pathlib import Path
from hashlib import sha256
import json, sys, subprocess
import numpy as np
import shapely
from scipy import ndimage as nd
from skimage.graph import MCP_Geometric
from data import keys, sites, rim

out=Path('docs/verification/map-514')
inputs=out/'terrain.npz'
h,w=1050,1092
if '--sample' in sys.argv:
    paths=['build/m507/height.bin','build/m510/shore.raw','build/m506/shore.raw']
    hashes={}
    for p in paths:
        with open(p,'rb') as f:
            digest=sha256()
            for block in iter(lambda:f.read(1<<20),b''): digest.update(block)
            hashes[p]=digest.hexdigest()
    dem=np.memmap(paths[0],'<i2','r',shape=(h,4,w,4)).mean((1,3)).round().astype('<i2')
    water=np.memmap(paths[1],'<i2','r',shape=(h*16,w*16))[8::16,8::16]>0
    water[150:,156:]=np.memmap(paths[2],'<i2','r',shape=(14400,14976))[8::16,8::16]>0
    np.savez_compressed(inputs,dem=dem,water=water)
    (out/'sources.json').write_text(json.dumps(hashes,indent=2)+'\n')
sample=np.load(inputs)
ranges={f['properties']['id']:shapely.geometry.shape(f['geometry'])
        for f in json.load(open('docs/verification/map-510/atlas/ranges.geojson'))['features']}
chart=json.loads(Path('game/world-chart.js').read_text().split('GameWorldChart=')[1].strip(';\n'))
prior=np.frombuffer(subprocess.check_output(["node","tools/map-514/protect.cjs"]),np.uint8).reshape(900,936).astype(bool)
for k,r in chart['districts'].items():
    if k in ('danhan','east_xianbei','taxila'):continue
    for a,b in zip(r[::2],r[1::2]): prior.flat[a:b]=True
prior=np.pad(prior,((150,0),(156,0)))
xy={keys[raw]:(x,y) for raw,_,x,y in rim['markers']}
runs={}
allocated=np.zeros((h,w),bool)
def encode(mask):
    return np.flatnonzero(np.diff(np.r_[False,mask.ravel(),False])).tolist()

def region(bounds,reach):
    l,t,r,b=bounds
    rows=slice((t+300)//2,(b+300)//2)
    cols=slice((l+312)//2,(r+312)//2)
    y,x=np.mgrid[t+1:b:2,l+1:r:2]
    elev=nd.gaussian_filter(sample['dem'][rows,cols].astype(float),1.1)
    slope=np.hypot(*np.gradient(elev))
    wet=sample['water'][rows,cols]
    cost=1+np.minimum(slope/380,1.9)+np.clip((elev-2300)/1800,0,2)+wet*2
    # Weight mountain passages and grazing corridors from the same centre
    # lines as the march planner. Uphill travel still costs more off-trail.
    corridors={}
    for raw,_,points,_ in rim['routes']:
        a,b=(keys[k] for k in raw.split('-'))
        if a not in reach or b not in reach: continue
        trail=shapely.geometry.LineString(points)
        pts=shapely.get_coordinates(
            shapely.line_interpolate_point(trail,np.arange(0,trail.length,1)))
        cells=np.ones_like(wet)
        cells[((pts[:,1]-t)/2).astype(int),((pts[:,0]-l)/2).astype(int)]=False
        band=nd.gaussian_filter(nd.distance_transform_edt(cells),2)
        for k in (a,b):
            corridors[k]=np.minimum(corridors.get(k,np.inf),band)
    surfaces=[]
    seeds={}
    for ident,(rx,ry) in reach.items():
        cx,cy=xy[ident]
        seed=int((cy-t)//2),int((cx-l)//2)
        seeds[ident]=seed
        dist,_=MCP_Geometric(cost,sampling=(2/ry,2/rx)).find_costs([seed])
        field=nd.gaussian_filter(dist,2)
        raw='kebi' if ident=='zhangbei' else ident
        if raw in ranges:
            hint=shapely.contains_xy(ranges[raw],72+x/26,50-y/30)
            field-=.31*nd.gaussian_filter(hint.astype(float),6)
        # Continuous landscape coordinates, never individual cell jitter.
        radius=18 if rx>85 else 6
        field=np.minimum(field,.405+np.hypot((x-cx)/rx,(y-cy)/ry)*.242+.30*corridors[ident]/radius)
        # Variation follows local aspect and distance. A uniform perturbation
        # cancels out on internal borders and leaves geometric bisectors.
        phase=(cx*.072+cy*.045)%6.283
        field+=.053*np.sin(.093*x+.047*y+phase)+.057*np.cos(.073*y-.052*x-phase)+.027*np.sin(.16*y-.14*x)
        # Existing seats remain inside their home territory, including at
        # the joins with the historic chart. Keep the shared frontier soft.
        for old in ('taxila','danhan','east_xianbei'):
            lon,lat=chart['sites'][old]
            d=np.hypot(x-26*(lon-72),y-30*(50-lat))
            field=np.maximum(field,1.52-d/(32 if old=="taxila" else 41 if old=="danhan" else 68)+.044*np.cos(.23*y))
        # A continuous buffer on the southwest side of the Tuul–Zhangbei
        # trail leaves the earlier Danhan seat connected to its grazing land.
        if ident in ('tuul','zhangbei','kerulen'):
            field=np.maximum(field,1+(y-206-.91*np.maximum(-27,x-1030)+5*np.sin(.08*x)+2*np.cos(.18*x))/34)
        if ident=='zhangbei':
            field=np.maximum(field,1+(y-274-4*np.cos(.14*x))/30)
        surfaces.append(field)
    # One simultaneous allocation; remove unreachable islands and inland
    # pinholes before the game traces each shared curve exactly once.
    zones=np.argmin(surfaces,axis=0)+1
    zones[(np.min(surfaces,axis=0)>1)|prior[rows,cols]]=0
    for i,(ident,seed) in enumerate(seeds.items(),1):
        labels,_=nd.label(zones==i)
        assert labels[seed],ident
        mask=labels==labels[seed]
        zones[(zones==i)&~mask]=0
        assert not (mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any()),ident
        mask|=nd.binary_fill_holes(mask)&(zones==0)&~prior[rows,cols]
        zones[mask]=i
        whole=np.zeros((h,w),bool)
        whole[rows,cols]=mask
        assert not (allocated & whole).any()
        allocated[whole]=True
        runs[ident]=encode(whole)
        print(ident,mask.sum(),len(runs[ident]))
region((-260,250,96,610),dict(purusa=(51,65),nagara=(44,76),kabul=(52,72),kapisa=(65,69),
    balkh=(64,56),emshi=(63,57),termez=(59,53),dalverzin=(58,54)))
region((300,-206,1320,350),dict(khovd=(174,109),orkhon=(151,110),tuul=(125,110),kerulen=(166,100),
    selenga=(167,89),zhangbei=(94,113)))
data=dict(keys=keys,sites={k:s[3:5] for k,s in sites.items()},runs=runs,
          wet=encode(allocated & sample['water']))
Path('game/map-rim-districts.js').write_text('// Generated by tools/map-514/terrain.py. 2-unit cells from (-312,-300).\n'
    +'globalThis.GameRimDistricts='+json.dumps(data,separators=(',',':'))+';\n')
