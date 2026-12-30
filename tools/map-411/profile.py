"""Screen hand-drawn alternatives against the 4.10 DSM, not palaeo-altitudes."""
import gzip
import json
import numpy as np
from scipy.ndimage import map_coordinates, median_filter
from shapely.geometry import LineString
from research import items
from pathlib import Path

early=json.loads(Path('docs/verification/map-411/initial-controls.json').read_text())
raw=gzip.decompress(Path('build/m410/public/layers.bin').read_bytes())
z=median_filter(np.frombuffer(raw,'<i2',2160*1800).reshape(1800,2160),5)
print('id stage samples min_m max_m max_rebound_m rebound_at')
for r in items:
    if r['group'] not in ('river','coast') or not r['coords']:
        continue
    for stage,coords in [('initial',early.get(r['id'])),('reviewed',r['coords'])]:
        if not coords:
            continue
        line=LineString(coords)
        p=np.array([line.interpolate(t).coords[0] for t in np.linspace(0,line.length,int(np.ceil(line.length/.005))+1)])
        h=map_coordinates(z,[(40-p[:,1])*360-.5,(p[:,0]-114)*360-.5],order=1,mode='nearest')
        rise=h-np.minimum.accumulate(h)
        print(r['id'],stage,len(p),h.min(),h.max(),rise.max(),','.join('%.3f'%x for x in p[rise.argmax()]))
