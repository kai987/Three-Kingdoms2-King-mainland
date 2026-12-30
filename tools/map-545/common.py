"""Map 5.45, north-up 2-unit cells. Original chart is offset (156,150)."""
from pathlib import Path
import json, sqlite3, zlib
import numpy as np
from scipy import ndimage as nd

build=Path('build/m545')
out=Path('docs/verification/map-545')
database=Path('docs/verification/map-544/world.gpkg')
shape=(1050,1092)
board=np.s_[150:,156:]
def loadjs(path,name):
    return json.loads(Path(path).read_text().split(name+'=')[1].strip(';\n'))
def loadgrid(path):
    return np.fromfile(path,'<u2').reshape(shape)
def encode(mask):
    return np.flatnonzero(np.diff(np.r_[False,mask.ravel(),False])).tolist()
def unpack(runs,size=shape):
    owner=np.zeros(size,'u1')
    for i,r in enumerate(runs.values(),1):
        for l,h in zip(r[::2],r[1::2]):
            assert not owner.flat[l:h].any()
            owner.flat[l:h]=i
    return owner
def point(lon,lat):
    return int((60-lat)*15),int((lon-60)*13)
def pin(s):
    return int((s['y']+300)//2),int((s['x']+312)//2)
def db():
    return sqlite3.connect('file:'+str(database)+'?mode=ro',uri=True)
def baseline():
    return loadjs(build/'before/world-chart.cjs','GameWorldChart'),loadjs(build/'before/map-rim-districts.cjs','GameRimDistricts')
def openings(mode='before'):
    return json.loads((build/mode/'catalog.json').read_text())
def terrain():
    return np.frombuffer(zlib.decompress(Path('game/map-source/road-relief.zlib').read_bytes()),'u1').reshape(900,936)
