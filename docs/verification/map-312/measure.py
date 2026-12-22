"""Sample displayed curves separately from the overview graph check."""
from functools import cache
from pathlib import Path
import json
import math
import re
import zlib

import numpy as np
from PIL import Image
from scipy.ndimage import maximum_filter

base = Path('build/m312')
raw = np.frombuffer(zlib.decompress(Path('game/map-source/road-relief.zlib').read_bytes()), 'u1').reshape(900,936)
land = (raw > 0) & (raw < 128)
upland = maximum_filter(np.where(land, raw, 0), 7) >= 45
r, g, b = np.asarray(Image.open('game/assets/map-wide.webp'), dtype=np.int16).transpose(2, 0, 1)
blue = (b-r > 31) & (g-r > 15)
del r, g, b


@cache
def measure(line):
    # Integrate by length along subdivided Q and L strokes, including bridges.
    samples = []
    for command, args in re.findall(r'([MLQ])([^MLQ]*)', line):
        values = [float(s) for s in args.split()]
        u,v = values[-2:]
        if command == 'L':
            samples.append((x,y,u,v))
        if command == 'Q':
            a,b = values[:2]
            n = max(6,math.ceil(math.hypot(x-u, y-v)*3))
            px,py = x,y
            for i in range(1,n+1):
                t = i/n
                qx = (1-t)**2*x + 2*t*(1-t)*a + t*t*u
                qy = (1-t)**2*y + 2*t*(1-t)*b + t*t*v
                samples.append((px,py,qx,qy))
                px,py = qx,qy
        x,y = u,v
    if not samples:
        return np.zeros(5)
    x,y,u,v = np.asarray(samples).T
    length = np.hypot(u-x,v-y)
    n = np.maximum(1, np.ceil(length*6).astype(int))
    index = np.repeat(np.arange(len(n)),n)
    t = (np.arange(n.sum())+.5 - (n.cumsum()-n)[index])/n[index]
    px,py = x[index]+(u-x)[index]*t,y[index]+(v-y)[index]*t
    a,b = (px/2).astype(int),(py/2).astype(int)
    wt = (length/n)[index]
    high = land[b,a] & upland[b,a]
    surface = blue[(py*3).astype(int),(px*3).astype(int)]
    return np.array([wt.sum(),wt[high].sum(),(wt[high]*raw[b[high],a[high]]).sum(),
                     wt[~land[b,a]].sum(),wt[surface].sum()])


def stats(lines):
    length,mountain,total,water,painted = sum(measure(line) for line in lines)
    return dict(length=round(length,3),mountain_cost=round(total/mountain,4),
                wet_pct=round(100*water/length,4),painted_pct=round(100*painted/length,4))


result = {}
for index in sorted({int(s.split()[1]) for s in (base/'scenes.txt').read_text().splitlines()}):
    data = json.loads((base/'curves'/f'{index}.json').read_bytes())
    result[index] = {side:stats(paths) for side, paths in data.items()}
print(json.dumps(result,indent=1))
for index,row in result.items():
    for measure_name in ('mountain_cost','wet_pct','painted_pct'):
        assert row['b'][measure_name] < row['a'][measure_name], (index, measure_name, row)
        assert row['b'][measure_name] < row['merged'][measure_name], (index, measure_name, row)
