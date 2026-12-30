"""Split exact open grid intervals after sealing the new coast. Retain stationing."""
import json
import math
from pathlib import Path
import subprocess
import sys
import numpy as np
import rasterio
import shapely as sh
from delta import OUT,SITE,X,Y,W,H,compact
sys.path.insert(0,'tools/punjab')
from derive import split

BASE='69b8fba773e2610f9abd68d0c324c416bdf6253f'

def restore(path):
    return subprocess.check_output(['git','show',BASE+':'+str(path)]).decode()

def install():
    path=Path('game/map-gis-data.js')
    header,body=restore(path).split('GameGISData=')
    gis=json.loads(body.rstrip(';\n'))
    with rasterio.open('docs/verification/map-554/water.tif') as f:
        wet=f.read(1,window=rasterio.windows.Window(312*8,300*8,1160*8,900*8))
        for src in ('docs/verification/map-564/guangxin.tif',SITE):
            with rasterio.open(src) as t:
                j,i=f.index(*t.xy(0,0))
                j-=300*8
                i-=312*8
                wet[j:j+t.height,i:i+t.width]=t.read(1)
    rows=[]
    box=sh.box(X,Y,X+W,Y+H)
    for j,(a,b,legs,pier) in enumerate(gis['roads']):
        pts=[p for _,ps in legs for p in ps]
        if not sh.LineString(pts).intersects(box):
            continue
        parts=split(pts,wet)
        spans=[p for w,p in parts if w]
        print(j,a,b,'wet',[(np.round(p[0],2).tolist(),round(sh.LineString(p).length,3)) for p in spans])
        assert parts[0][0]==parts[-1][0]==0
        assert sh.LineString(pts).hausdorff_distance(sh.LineString([p for _,ps in parts for p in ps]))<1e-7
        if len(parts)==len(legs) and all(math.dist(p[0],q[0])<1e-6 and math.dist(p[-1],q[-1])<1e-6 for (_,p),(_,q) in zip(parts,legs)):
            continue
        gis['roads'][j][2]=parts
        rows.append(dict(index=j,source=a,target=b,before=len(legs)//2,crossings=[[p[0],p[-1]] for p in spans]))
    (OUT/'crossings.json').write_text(compact(rows)+'\n')
    path.write_text(header+'GameGISData='+compact(gis)+';\n')

if __name__=='__main__':
    install()
