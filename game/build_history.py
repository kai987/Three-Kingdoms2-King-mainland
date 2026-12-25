"""Compile the hand-read historical atlas. No runtime GIS/network dependencies."""
import base64
import json
import re
import subprocess
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
INPUT = HERE / 'config/atlas'


def laea(points, params):
    lon0, lat0, scale, x, y = params
    delta, lat = np.radians(points - [lon0, 0]).T
    s, c = np.sin(np.radians(lat0)), np.cos(np.radians(lat0))
    north = np.sin(lat)
    along = np.cos(lat) * np.cos(delta)
    k = scale * np.sqrt(2 / (1 + s * north + c * along))
    return np.column_stack((x + k * np.cos(lat) * np.sin(delta), y - k * (c * north - s * along)))


def register():
    control = np.loadtxt(INPUT / 'controls.txt')
    def errors(params):
        return (laea(control[:, :2], params) - control[:, 2:]).ravel()
    fit = least_squares(errors, [105, 36, 1730, 950, 510], loss='soft_l1', f_scale=12,
                        bounds=([80, 15, 1200, 100, 0], [125, 56, 2500, 1600, 1200]))
    return fit.x, np.linalg.norm(fit.fun.reshape((-1, 2)), axis=1)


def inverse(pixels, params):
    lon0, lat0, scale, x0, y0 = params
    x, y = ((pixels - (x0, y0)) / (scale, -scale)).T
    s, c = np.sin(np.radians(lat0)), np.cos(np.radians(lat0))
    a = 1 - (x*x + y*y)/2
    b = np.sqrt((1+a)/2)
    return np.column_stack((lon0 + np.degrees(np.arctan2(x*b, a*c - y*b*s)),
                            np.degrees(np.arcsin(a*s + y*b*c))))


def lines(name):
    for row in (INPUT / name).read_text().splitlines():
        if row and not row.startswith('#'):
            yield row


def pairs(tokens):
    return np.array([v.split(',') for v in tokens], dtype=float)


def projected(coords):
    return (coords - [72, 50]) * [26, -30]


def district_paths(ref, params):
    """Classify once in the supplied reference plane, then invert the vertices.
    Interior strokes constrain the partition between the observed boundary bands.
    Preserve narrow seats even where a stylized swatch lies across a site.
    """
    import cv2
    from scipy.spatial import cKDTree
    cv2.setNumThreads(1)
    shift = np.array([680, 140])
    frame = np.zeros((2048, 1920), np.uint8)
    samples, outlines = [], []
    for row in lines('interior.txt'):
        head, *segments = row.split()
        if head == '@':
            outline = ((pairs(segments)-shift)*2).astype(np.int32)
            outlines.append(outline)
            cv2.fillPoly(frame, [outline], 1)
            continue
        for segment in segments:
            limits, code = segment.split(':')
            start, end = map(int, limits.split('-'))
            samples.extend((x, int(head), int(code)) for x in range(start, end+1))
    strokes = np.array(samples)
    # Do not split off an unrelated pocket around an uncertain label.
    tree = cKDTree(ref)
    distance, nearest = tree.query(strokes[:, :2])
    strokes = strokes[(nearest == strokes[:, 2]) | (distance > 8)]
    anchors = np.rint((ref-shift)*2).astype(np.int32)
    for x, y in anchors:
        cv2.circle(frame, (x,y), 8, 1, -1)
    sites = np.vstack((strokes[:, :2], ref))
    codes = np.r_[strokes[:, 2], np.arange(len(ref))]
    tree = cKDTree(sites)
    field = np.zeros_like(frame)
    for top in range(0, len(frame), 48):
        y, x = np.nonzero(frame[top:top+48])
        y += top
        _, indices = tree.query(np.column_stack((x,y))*.5+shift)
        field[y,x] = codes[indices]+1
    # Suppress tiny single-band islands. Renormalise shared edges after
    # smoothing so a location cannot belong to two interior districts.
    for i, (x,y) in enumerate(anchors, 1):
        cv2.circle(field, (x,y), 4, i, -1)
    field = cv2.medianBlur(field, 9)
    scores = np.zeros_like(frame)
    result = np.zeros_like(frame)
    for i in range(1, len(ref)+1):
        x,y,w,h = cv2.boundingRect((field == i).astype(np.uint8))
        crop = np.s_[max(0,y-8):y+h+8,max(0,x-8):x+w+8]
        weights = cv2.GaussianBlur((field[crop] == i).astype(np.uint8)*255, (15,15), 3)
        better = weights > scores[crop]
        result[crop][better] = i
        scores[crop][better] = weights[better]
    result[frame==0] = 0
    # The Hainan outline belongs to the island commandery even though
    # its seat Xuwen was on the opposite side of the strait.
    hainan = np.zeros_like(frame)
    cv2.fillPoly(hainan, [outlines[1]], 1)
    result[hainan > 0] = 96
    return result, shift


def guides(result, shift, params, cities, provinces):
    """Register the hand-read colour bands at the centre of each land cell."""
    from geographic_grid import W, H, STEP, inverse as native_inverse
    y, x = np.indices((H//STEP, W//STEP))
    ll = native_inverse((x+.5)*STEP, (y+.5)*STEP)
    u, v = np.floor((laea(np.column_stack([a.ravel() for a in ll]), params)-shift)*2).astype(int).T
    valid = (u>=0) & (v>=0) & (u<result.shape[1]) & (v<result.shape[0])
    marks = np.zeros(u.shape, np.uint8)
    marks[valid] = result[v[valid], u[valid]]
    ends = np.r_[0, np.flatnonzero(np.diff(marks))+1, len(marks)]
    runs = bytearray()
    for start, end in zip(ends, ends[1:]):
        for p in range(start, end, 255):
            runs.extend([min(255, end-p), marks[start]])
    return dict(width=W//STEP, height=H//STEP, step=STEP, ids=[r['id'] for r in cities],
                provinces=provinces, runs=base64.b64encode(runs).decode('ascii'))


def shared_paths(result, shift, params, places, provinces):
    """Give adjacent polygons the exact same projected curve in reverse order."""
    import cv2
    field = np.zeros((2400, 3300), np.uint8)
    x, y = shift*2
    field[y:y+result.shape[0], x:x+result.shape[1]] = result
    for row in lines('west.txt'):
        head, vertices = row.split('|')
        code = places.index(head.split()[0])+1
        cv2.fillPoly(field, [(pairs(vertices.split())*2).astype(np.int32)], code)
    field[field == 0] = len(places)+1
    names = [provinces.get(key) for key in places]
    data = json.loads(subprocess.check_output(
        ['node', HERE/'build_history_curves.cjs', str(field.shape[1]), str(field.shape[0]), json.dumps(names)],
        input=field.tobytes()))
    pair = re.compile(r'([0-9.]+) ([0-9.]+)')
    def convert(d):
        pixels = np.array(pair.findall(d), float)
        xy = iter(projected(inverse(pixels, params)))
        return pair.sub(lambda _: '%.1f,%.1f' % tuple(next(xy)), d)
    return [convert(d) for d in data['paths']], convert(data['border'])


def maritime_path(vertices):
    # Adjacent sites share the same bowed chord, even for the two alternative
    # Kyushu groupings. Keep uncertainty visible in the dashed stroke.
    pts = projected(vertices)
    d = 'M%.2f,%.2f' % tuple(pts[0])
    for a, b in zip(pts, np.roll(pts, -1, axis=0)):
        u, v = sorted((a, b), key=tuple)
        dx, dy = v-u
        ctrl = (u+v)*.5 + np.array([-dy, dx])*.13*np.sin(u.sum()+v.sum())
        d += 'Q%.2f,%.2f %.2f,%.2f' % (*ctrl, *b)
    return d+'Z'

def compile_atlas():
    import cv2
    params, residuals = register()
    game = json.loads((HERE / 'data/campaigns/208-10.json').read_bytes())
    catalog = game['city_coordinates']
    cities = []
    for row in lines('seats.txt'):
        key, name, seat, locality, source, *pair = row.split()
        cities.append(dict(id=key, name=name, seat=seat, locality=locality, source=source,
                           region='C', ll=list(map(float, pair or catalog[key]))))
    assert [r['id'] for r in cities] == [r['id'] for r in game['cities']]
    count = len(cities)
    for row in lines('supplement.txt'):
        key, name, seat, locality, source, x, y = row.split()
        cities.append(dict(id=key, name=name, seat=seat, locality=locality, source=source,
                           region='A', ll=[float(x), float(y)]))
    ref = laea(np.array([r['ll'] for r in cities]), params)
    provinces = {}
    for row in lines('provinces.txt'):
        name, *ids = row.split()
        for key in ids:
            assert key not in provinces, key
            provinces[key] = name
    assert provinces.keys() == {c['id'] for c in cities} - {'guonei', 'yizhou', 'luzon'}
    result, shift = district_paths(ref, params)
    admin = guides(result, shift, params, cities, provinces)
    western = [row.split()[0] for row in lines('west.txt')]
    places = admin['ids'] + western
    paths, admin['border'] = shared_paths(result, shift, params, places, provinces)
    for city, shape in zip(cities, paths):
        city['d'] = shape
    report = dict(laea=params.round(6).tolist(), residual_px=residuals.round(2).tolist(),
                  rms_px=round(np.mean(residuals**2)**.5, 2), seats=count, supplemental=len(cities)-count,
                  corrected=[r['id'] for r in cities[:count] if catalog[r['id']] != r['ll']],
                  unmatched=[], offshore=[])
    mask = cv2.imread(str(HERE/'assets/map-wide-land.png'), cv2.IMREAD_UNCHANGED)[:,:,3]
    seats = cities.copy()
    for filename in ['west.txt', 'maritime.txt']:
        for line in lines(filename):
            meta, vertices = line.split('|')
            if filename == 'west.txt':
                region = 'X'
                key, name, seat, locality, x, y = meta.split()
            else:
                region, key, name, seat, locality, x, y = meta.split()
            ll = [float(x), float(y)]
            points = pairs(vertices.split())
            shape = ''
            if len(points):
                if region=='X':
                    points = inverse(points, params)
                if cv2.pointPolygonTest(points.astype(np.float32), tuple(ll), False) < 0:
                    report['unmatched'].append(key)
                shape = paths[places.index(key)] if region=='X' else maritime_path(points)
            seats.append(dict(id=key, name=name, seat=seat, locality=locality.replace('_',' '),
                              source=region, region=region, ll=ll, d=shape))
    for site in seats:
        x,y = np.rint(projected(np.array(site['ll']))).astype(int)
        assert 0 <= x < 1872 and 0 <= y < 1800
        if mask[y-3:y+4,x-3:x+4].max() == 0:
            report['offshore'].append(site['id'])
    report['entries'] = len(seats)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report['unmatched'] or report['offshore']:
        raise ValueError('Check registration and land proximity')
    from gis_districts import compile_districts
    admin['survey'] = compile_districts()
    return {'map-history-data.js': ('GameHistoricalPlaces', seats),
            'map-administration.js': ('GameMapAdministration', admin)}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    for filename, (key, data) in compile_atlas().items():
        target = HERE/filename
        content = 'globalThis.' + key + '=' + json.dumps(data, ensure_ascii=False, separators=(',',':')) + ';\n'
        if check and target.read_text() != content:
            raise SystemExit('Stale historical atlas: '+filename)
        if not check:
            target.write_text(content)
