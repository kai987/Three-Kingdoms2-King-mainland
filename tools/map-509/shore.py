"""Check the two revised painted approaches against the Map 5.06 land mask."""
from pathlib import Path
from hashlib import sha256
import sys
import numpy as np

# Preserve a lossless local excerpt so rechecking does not need the full raster.
target = Path('docs/verification/map-509/shore.bin')
x0, y0 = 1510, 489
if '--extract' in sys.argv:
    source = Path('build/m506/shore.raw')
    field = np.memmap(source, '<i2', 'r', shape=(14400, 14976))
    region = field[y0*8:(y0+14)*8, x0*8:(x0+21)*8] > 0
    target.write_bytes(np.packbits(region).tobytes())
    print(source,sha256(source.read_bytes()).hexdigest())
wet = np.unpackbits(np.frombuffer(target.read_bytes(),'u1')).reshape(14*8,21*8)
for key, x, y, dx, dy in [('ito',1513.98,493.8,0,4), ('fumi',1521.26,492.9,4.5,4)]:
    t = np.linspace(0,1,161)
    i, j = np.floor([(x-x0+t*dx)*8,(y-y0+t*dy)*8]).astype(int)
    line = wet[j,i].sum()+wet[j[1:],i[:-1]].sum()+wet[j[:-1],i[1:]].sum()
    l, r = np.floor((np.array([-2.7,2.7])+x+dx-x0)*8).astype(int)
    u, b = np.floor((np.array([-2.7,2.7])+y+dy-y0)*8).astype(int)
    assert 0<=l<r<wet.shape[1] and 0<=u<b<wet.shape[0]
    town = wet[u:b+1,l:r+1].sum()
    print(key,'centre',x+dx,y+dy,'approach wet samples',line,'wet footprint cells',town)
    assert line==town==0
