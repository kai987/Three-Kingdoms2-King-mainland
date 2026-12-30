"""Independently verify elevations and prominence from the frozen DEM."""
from pathlib import Path
from base64 import b64decode
import json
import hashlib
import numpy as np

raw=Path('build/m35/extent.json').read_bytes()
report=json.loads(Path('game/map-source/extent.json').read_text())
assert report['grid']==hashlib.sha256(raw).hexdigest()=='345728087da05e5e851e9c000683fdb059c3459fe03e1c4ed13a3a9c941e1f12'
levels=np.frombuffer(b64decode(json.loads(raw)['levels']),dtype='<u2').reshape(1800,1872)
peaks=report['stats']['northernPeaks']
assert peaks and len({(x,y) for x,y,*_ in peaks})==len(peaks)
for x,y,z,rise,kind,tilt in peaks:
    assert z==levels[y,x] and z>=1370
    assert all(z>=levels[max(0,y+b),x+a] for a,b in [(-2,0),(2,0),(0,-2),(0,2)])
    local=[z]+[int(levels[max(0,y+b),x+a]) for a in (-6,6) for b in (-5,5)]
    assert max(local)-min(local)==rise and rise>=260
    assert kind!=0 or z>=3460
    assert abs(tilt)<=47
print('total',len(peaks),'minimum relief',min(row[3] for row in peaks))
for name,x0,y0,x1,y1 in [('Altai',446,0,620,168),('Khangai',635,42,840,150),
                         ('Khentii',885,0,1020,93),('Gobi',760,158,1020,230),
                         ('East',1060,30,1200,150)]:
    sample=[p for p in peaks if x0<=p[0]<x1 and y0<=p[1]<y1]
    tile=levels[y0:y1,x0:x1]
    print(name,len(sample),'peaks, terrain median/max',int(np.median(tile)),int(tile.max()))
