"""Independent controls on the compiled shoreline, registry and route lengths."""
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import rasterio

base='61c13579ccd3890d369edf191dc6fe558aa6452f'
path='game/config/route-passages.json'
a=json.loads(subprocess.check_output(['git','show',base+':'+path]))
b=json.loads(Path(path).read_bytes())
name='game/map-realms.js'
a['sources'][name]=hashlib.sha256(Path(name).read_bytes()).hexdigest()
assert a==b
print('baseline passages', {k:len(v) for k,v in b.items() if k!='sources'})
def asset(name):
    return json.loads(Path('game/map-'+name+'.js').read_text().split('=',1)[1].strip(';\n'))
coast=asset('coasts')
with rasterio.open('docs/verification/map-554/water.tif') as ds:
    water=ds.read(1)
def dry(lines):
    count,total=0,0
    for line in lines:
        xy=np.asarray(line)
        ends=np.r_[0,np.linalg.norm(np.diff(xy,axis=0),axis=1).cumsum()]
        along=np.unique(np.r_[ends,np.arange(0,ends[-1],1/32)])
        x,y=[np.floor(8*(offset+np.interp(along,ends,v))).astype(int) for offset,v in zip([312,300],xy.T)]
        count+=int(np.sum(water[y,x]==0))
        total+=len(x)
    return count,total
counts=dry(coast['lanes'])
print('marine samples on dry land / all samples',counts)
assert counts[0]==0
