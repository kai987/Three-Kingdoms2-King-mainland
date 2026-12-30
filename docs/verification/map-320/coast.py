"""Derive the unchanged part of three surveys from the two named builds."""
import json
import sys
from pathlib import Path
from hashlib import sha256
from base64 import b64decode
import numpy as np
from PIL import Image

sys.path.insert(0,'game')
import build_road_field as road
from jinzhou_survey import SURVEY

base = Path('build/m320/base')
report = {}


def record(name, old, new, bounds):
    x,y,w,h = bounds
    delta = old != new
    print(name,'local', int(delta[y:y+h,x:x+w].sum()))
    delta[y:y+h,x:x+w] = False
    indices = np.flatnonzero(delta)
    print(name,'outside',len(indices))
    report[name] = dict(raster=sha256(new.tobytes()).hexdigest(),
                        outside=[[int(i),int(old.flat[i])] for i in indices])


def field(script):
    buf = b64decode(script.split('"')[1])
    out = bytearray()
    it = iter(buf)
    for v in it:
        if v == 255:
            count = next(it)
            out.extend([next(it)]*count)
        else:
            out.append(v)
    return np.frombuffer(out,'u1').reshape(900,936)


def water(root, name):
    with Image.open(root/'assets/map-detail'/name) as src:
        r,g,b=np.asarray(src,dtype=np.int16)[1:-1,1:-1,:3].transpose(2,0,1)
        return (b-r>31)&(g-r>15)


record('field',field((base/'map-road-field.js').read_text()),field(road.build(raw=True)),(642,162,6,6))
for name,box in [('eqc-4-1.webp',(288,192,96,96)),('laea-2-0.webp',(2080,1184,128,112))]:
    record(name,water(base,name),water(Path('game'),name),box)
SURVEY.write_text(json.dumps(report,separators=(',',':'))+'\n')
