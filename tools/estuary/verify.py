"""Decode installed panels independently and check the delta against the GIS."""
from hashlib import sha256
import csv
import subprocess
import cv2
import numpy as np
import rasterio
import shapely as sh
import hydro
from delta import upstream, EAST, OUT, WORK, SITE, LINKS, X,Y,W,H
from roads import BASE
from terrain import read
from check import previous_windows

def digest(data):
    return sha256(data).hexdigest()

def manifests():
    rows=[['season','panel','previous_sha256','webp_sha256','raw_sha256','bytes']]
    for season in hydro.SEASONS:
        for panel in ['eqc-6-5','eqc-7-5','world','expanded']:
            asset=hydro.TILES/('' if season=='autumn' else season)/(panel+'.webp')
            previous=subprocess.check_output(['git','show',BASE+':'+str(asset)])
            raw=WORK/season/(panel+'.rgb')
            rows.append([season,panel,digest(previous),digest(asset.read_bytes()),
                         digest(raw.read_bytes()) if raw.exists() else '-',asset.stat().st_size])
    with (OUT/'assets.tsv').open('w') as stream:
        csv.writer(stream,delimiter='\t',lineterminator='\n').writerows(rows)
    previous_windows(rows)
    # Repeat the 5.59 marine sampling on the deployed layer stack.
    with rasterio.open('docs/verification/map-554/water.tif') as base:
        grid=base.read(1)
        for patch in (OUT.parent/'map-564/guangxin.tif',OUT.parent/'punjab/punjab.tif',SITE):
            with rasterio.open(patch) as f:
                j,i=base.index(*f.xy(0,0))
                grid[j:j+f.height,i:i+f.width]=f.read(1)
    n=dry=0
    for line in read('coasts')['lanes']:
        line=np.asarray(line)
        ends=np.r_[0,np.linalg.norm(np.diff(line,axis=0),axis=1).cumsum()]
        along=np.unique(np.r_[ends,np.arange(0,ends[-1],1/32)])
        x,y=[np.floor(8*(offset+np.interp(along,ends,v))).astype(int) for offset,v in zip([312,300],line.T)]
        dry+=int(np.sum(grid[y,x]==0))
        n+=len(x)
    print('marine samples on dry land / all samples',dry,n)
    assert dry==0 and n>200000

def verify():
    original=hydro.masks
    with rasterio.open(SITE) as f:
        water=f.read(1)
    stamps=[['version','channel','samples','missing','disconnected']]
    west=[['view','old_through_channel','separate','luoding','xinxing','cangwu','grounded','disconnected','ocean_tint']]
    flow={name:line for name,_,line in upstream()}
    flow['羅定江']=sh.line_merge(sh.MultiLineString([flow['羅定江'],flow.pop('西江南江口段')]))
    flow['蒼梧']=sh.LineString(read('gis-data')['paths']['611,793:737,796'][1])
    def masks():
        for name,z,grid,_ in original(X,Y,W,H):
            if name=='GIS':
                grid=water
            labels=cv2.connectedComponents(grid,connectivity=4)[1]
            assert labels[-3,-3]
            ocean=labels==labels[-3,-3]
            # Below the two mouths the dry divide must separate the two
            # catchments, even if they connect farther north via the Xijiang.
            block=grid[(811-Y)*z:(830-Y)*z,(1013-X)*z:(1054-X)*z]
            local=cv2.connectedComponents(block,connectivity=4)[1]
            # Blue hill shadows are not river pixels unless sea connected.
            cut=ocean[(815-Y)*z:(829-Y)*z,(1014-X)*z:(1025-X)*z]
            # The former north-south leg ran the entire height of this box.
            # Near the mouth DEM shadows can touch the bank but cannot span it.
            labels=cv2.connectedComponents(cut.astype('u1'),connectivity=4)[1]
            bridge=int(bool(set(labels[0]).intersection(labels[-1])-{0}))
            groups=[]
            totals=[]
            dry=lost=0
            for k,line in flow.items():
                pts=sh.get_coordinates(sh.line_interpolate_point(line,np.r_[np.arange(0,line.length,1/32),line.length]))
                u,v=np.floor((pts-[X,Y])*z).astype(int).T
                totals.append(len(u))
                dry+=int((grid[v,u]==0).sum())
                lost+=int((~ocean[v,u]).sum())
                if k!='蒼梧':
                    sel=v>=(811-Y)*z
                    group=np.unique(local[v[sel]-(811-Y)*z,u[sel]-(1013-X)*z])
                    assert len(group)==1 and group[0],(name,k,group)
                    groups.append(group[0])
            west.append([name,bridge,int(len(set(groups))==2),*totals,dry,lost,int(cut.sum())])
            assert (not cut.any() if name=="GIS" else not bridge) and len(set(groups))==2 and not (dry or lost),west[-1]
            for k,line in LINKS.items():
                p=np.array(line)-[X,Y]
                sample=np.vstack([np.linspace(a,b,100) for a,b in zip(p,p[1:])])
                u,v=np.floor(sample*z).astype(int).T
                window=np.zeros_like(grid)
                cv2.polylines(window,[np.floor(p*z).astype('i4')],False,1,z*3)
                region=cv2.connectedComponents(grid*window,connectivity=4)[1]
                stamps.append([name,k,len(u),int((grid[v,u]==0).sum()),int((~ocean[v,u]).sum())])
                assert ocean[v,u].all() and len(np.unique(region[v,u]))==1, stamps[-1]
            j=(EAST-X)*z
            yield name,z,grid[:,j:],ocean[:,j:]
    hydro.ROOT=OUT
    hydro.masks=masks
    lines=list(hydro.rivers())
    hydro.check(lines)
    hydro.water=lambda *args:water[:,(EAST-X)*8:]
    hydro.figure(lines)
    with (OUT/'divide.tsv').open('w') as stream:
        csv.writer(stream,delimiter='\t',lineterminator='\n').writerows(west)
    with (OUT/'channels.tsv').open('w') as stream:
        csv.writer(stream,delimiter='\t',lineterminator='\n').writerows(stamps)
    for key,(mark,berth,kind) in read('gis-data')['ports'].items():
        u,v=np.floor((np.asarray(mark)-[X,Y])*8).astype(int)
        if 1<=v<H*8-1 and 1<=u<W*8-1:
            x,y=np.floor((np.asarray(berth)-[X,Y])*8).astype(int)
            near=water[v-1:v+2,u-1:u+2]
            print(key,mark,berth,near.min(),near.max(),water[y,x])
            assert near.min()==0 and near.max()==1 and water[y,x],key

if __name__=='__main__':
    verify()
    manifests()
