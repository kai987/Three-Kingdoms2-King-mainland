"""Read-only trace of three screenshot contacts to the deployed survey and ink."""
from pathlib import Path
from collections import defaultdict
import sys
import json
import sqlite3
import numpy as np
import shapely as sh
from scipy.optimize import least_squares

sys.path.insert(0, 'tools/map-512')
from sites import city_positions


def load(layer):
    return json.loads(Path(f'game/map-{layer}.js').read_text().split('=', 1)[1].strip(';\n'))


survey, edition, gis = map(load, ('survey', 'shores', 'gis-data'))
lanes = {key: sh.LineString(v[1]) for key, v in gis['paths'].items() if v[0] == 'river'}
tree = sh.STRtree(list(lanes.values()))
# Register against visible sailing dots outside the three marked sections.
dots = np.array([(45, 95), (135, 114), (235, 130), (283, 217), (302, 280),
                 (415, 331), (477, 351), (553, 440), (629, 347), (713, 251),
                 (836, 149), (940, 95), (1093, 149), (1221, 215), (1283, 267),
                 (1032, 590), (961, 559), (913, 572), (812, 647), (694, 630),
                 (526, 723), (368, 751), (273, 481), (212, 335), (25, 201)])
seats = {k: q for d, k, t, p, q in city_positions(gis) if d == '20001'}
towns = np.array([seats[k] for k in ('qiao', 'xiapi')])
pins = np.array([[176, 238], [939, 221]])


def residual(params):
    x, y, scale = params
    points = sh.points(dots / scale + [x, y])
    return np.r_[sh.distance(points, tree.geometries.take(tree.nearest(points))) * scale,
                 ((towns - [x, y])*scale - pins).ravel()]


fit = least_squares(residual, [1129.58, 467.02, 14.385], loss='soft_l1', f_scale=4)
x, y, scale = fit.x
print('Screen fit EQC left, top, px per unit, median residual px',
      np.round(fit.x, 3).tolist(), round(float(np.median(abs(fit.fun))), 2))
# Project only to identify the map window. All distances below use the true
# geodata, not a conversion from the width of the user's red marks.
station = {}
for calendar, ids in survey['dates'].items():
    refs = defaultdict(list)
    for city, i in ids.items():
        shape = edition['shapes'].get(str(i), survey['shapes'][i])
        for ring in shape[0]:
            for n in ring:
                if abs(n) in (331,332,363,364,936):
                    refs[abs(n)].append((city, n))
    for arc, pair in refs.items():
        assert len(pair) == 2 and sum(n for _, n in pair) == 0
    station[calendar] = refs
print('Dated interfaces', len(station))
db = sqlite3.connect('file:docs/verification/map-554/world.gpkg?mode=ro', uri=True)
for key in ('875,347:1006,354', '1031,375:996,379', '945,381:996,379'):
    names = db.execute("select distinct river from navigable where lanes like ? order by river", ('%'+key+'%',))
    print(key,[name for name, in names])
print('arc, cities, epochs, registered portions, vertex, approx screen x/y, nearest channel, cross-track units')
for arc, span in [(331,range(12,15)),(332,range(42,45)),(364,range(3,8)),(363,range(13)),(936,range(4,13))]:
    key = str(arc)
    active = [(day, sorted(city for city, n in refs[arc])) for day, refs in station.items() if arc in refs]
    ink = edition['riverStrokes'].get(key, [])
    print(arc,sorted(set(tuple(row) for day,row in active)),len(active), [(a,b) for a,b,_ in ink])
    points = np.array(edition['arcs'].get(key, survey['arcs'][arc-1])).reshape(-1,2)/32
    for i in span:
        pt = points[i]
        nearest = tree.nearest(sh.Point(pt))
        distance = tree.geometries[nearest].distance(sh.Point(pt))
        print(i, np.rint((pt - [x, y])*scale).astype(int).tolist(), list(lanes)[nearest], round(distance,4))
    for a,b,ids in ink:
        for line in ids:
            if line in lanes:
                assert lanes[line].buffer(1/32).covers(sh.LineString(points[a:b+1]))
