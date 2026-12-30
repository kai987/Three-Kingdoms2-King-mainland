"""Trace the historic Patna sample and three outlet failures without installing a map."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cv2
import fiona
import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.windows import Window
from scipy.spatial import cKDTree

cv2.setNumThreads(1)
out = Path('build/m551')
out.mkdir(exist_ok=True)
db = 'docs/verification/map-548/world.gpkg'
ds = rasterio.open('docs/verification/map-548/water.tif')


def sample(wall=True, approach=True):
    # Run the unchanged 5.0 sample with isolated outputs. The Ganges sample
    # has no protected centreline or lane in that version's survey.
    cut = runpy.run_path('tools/map-500/survey.py')['cut']
    ellipse, line = cv2.ellipse, cv2.polylines

    def draw_wall(img, centre, *args, **kwargs):
        if wall or centre != (650, 784):  # Pataliputra + original 64 px padding
            return ellipse(img, centre, *args, **kwargs)

    def draw_approach(img, lines, closed, color, width, *args, **kwargs):
        if approach or width != 24:
            return line(img, lines, closed, color, width, *args, **kwargs)

    with TemporaryDirectory(dir=out) as tmp:
        cut.__globals__['work'] = Path(tmp)
        cut.__globals__['profiles'] = json.loads(Path('build/m500/site/rivers.json').read_bytes())
        with patch.object(cv2, 'ellipse', draw_wall), patch.object(cv2, 'polylines', draw_approach):
            cut('ganges', 305, 687)
        wet = np.fromfile(Path(tmp) / 'ganges.bin', '<f4', count=1024 * 1536).reshape(1024, 1536) > 0
    if wall and approach:
        old = np.unpackbits(np.fromfile('build/m500/site/ganges.mask', 'u1'), bitorder='little')
        assert np.array_equal(wet, old.reshape(wet.shape))
    return wet.reshape(512, 2, 768, 2).sum((1, 3)) >= 2


def outlets():
    xy, labels = [], []
    with fiona.open(db, layer='channel_profiles') as layer:
        for feature in layer:
            props = feature.properties
            if props['mode'] != 'model':
                continue
            for point, width in zip(feature.geometry.coordinates, json.loads(props['width32']), strict=True):
                if width:
                    xy.append(point)
                    labels.append(props['river'])
    tree = cKDTree(np.asarray(xy) * [26, 30])
    for row in Path('build/m548/as-mouths.tsv').read_text().splitlines():
        key, lon, lat, area, flow = map(float, row.split())
        if key not in (41067217, 41284417, 41386179, 41386700, 41392598):
            continue
        if 92.5 < lon < 127.9 and 14.8 < lat < 43.3:
            print(int(key), 'excluded by survey rectangle')
            continue
        distance, index = tree.query([lon * 26, lat * 30])
        print(int(key), labels[index], round(float(distance), 2), 'outside match' if distance > 10 else 'candidate')


def pix(point):
    return np.floor((np.array(point) - [60, 60]) * [208, -240]).astype(int)


def connected(field, x, y, start, goal):
    _, labels = cv2.connectedComponents(field, connectivity=8)

    def group(point):
        i, j = pix(point) - [x, y]
        if labels[j, i]:
            return labels[j, i]
        ys, xs = np.nonzero(labels)
        k = np.argmin((ys - j) ** 2 + (xs - i) ** 2)
        assert np.hypot(ys[k] - j, xs[k] - i) <= 25
        return labels[ys[k], xs[k]]

    a, b = group(start), group(goal)
    return bool(a == b), np.where(labels == b, 2, np.where(labels == a, 1, field * 3)).astype('u1')


def panel(n, ul, br, start, goal):
    x, y = pix(ul)
    u, v = pix(br)
    xx, yy = x - 2496, y - 2400
    w, h = map(int, [u - x, v - y])
    data = []
    stages = ['4.26', '5.0', '5.48', '对照实验'] if n == 0 else ['4.26', '5.48']
    for label in stages:
        if label == '5.48':
            field = ds.read(1, window=Window(x, y, w, h))
        elif label == '对照实验':
            field = control.astype('u1')
        else:
            version = '426' if label == '4.26' else '50w'
            raw = np.memmap('build/m' + version + '/water.raw', 'u1', 'r', shape=(14400, 14976))
            field = (raw[yy:yy+h, xx:xx+w] == 1).astype('u1')
            if label == '5.0':
                window = np.s_[yy-687*8:yy-687*8+h, xx-305*8:xx-305*8+w]
                assert np.array_equal(field, sample()[window])
                control = sample(wall=False)[window]
                for wall in (True, False):
                    alternate = sample(wall=wall, approach=False)[window].astype('u1')
                    assert connected(alternate, x, y, start, goal)[0] == (not wall)
        joined, colors = connected(field, x, y, start, goal)
        assert joined == (n == 0 and label in ['4.26', '对照实验'])
        paths = [''] * 4
        for geo, value in shapes(colors, mask=colors > 0):
            for ring in geo['coordinates']:
                paths[int(value)] += 'M' + ' '.join('%d,%d' % (i, j) for i, j in ring) + 'Z'
        data.append(dict(stage=label, connected=joined, paths=paths))
    extra = ''
    if n == 0:
        cx, cy = 341.64 * 8 - xx, 732 * 8 - yy
        extra = (f'<ellipse cx="{cx}" cy="{cy}" rx="36" ry="23.5" transform="rotate(6 {cx} {cy})" '
                 'fill="#da7836" fill-opacity=".16" stroke="#e78a53" stroke-width=".72" stroke-dasharray="2 1.1"/>'
                 f'<circle cx="{cx}" cy="{cy}" r="1.2" fill="#fff6c5"/>'
                 f'<text x="{cx}" y="{cy+8}" text-anchor="middle" fill="#fff6c5" font-size="4.5">华氏城</text>')
        with fiona.open(db, layer='channel_profiles') as layer:
            row = next(r for r in layer if r.properties['river'] == 'Ganges' and r.properties['stations'] > 900)
            points = (np.asarray(row.geometry.coordinates) - [60, 60]) * [208, -240] - [x, y]
            widths = json.loads(row.properties['width32'])
            for i in range(1, len(points)):
                a, b = points[i-1], points[i]
                if max(a[0], b[0]) < 0 or min(a[0], b[0]) > w:
                    continue
                color = '#ffdc6b' if not widths[i] else '#e7faf5'
                extra += f'<path stroke="{color}" stroke-width=".7" d="M{a[0]:.2f},{a[1]:.2f}L{b[0]:.2f},{b[1]:.2f}"/>'
    print(n, [(s['stage'], s['connected']) for s in data])
    return dict(w=w, h=h, versions=data, extra=extra)


if __name__ == '__main__':
    outlets()
    items = [
        panel(0, (84.81, 26.00), (85.80, 25.30), (85.15, 25.73), (85.53, 25.57)),
        panel(1, (104.10, 12.05), (108.35, 8.1), (105.7, 10.3), (107.2, 9.22)),
        panel(2, (93.38, 18.38), (97.15, 15.25), (95.4, 17.65), (95.26, 15.5)),
        panel(3, (87.25, 24.58), (91.38, 21.03), (89.25, 23.95), (90.55, 21.15)),
    ]
    template = Path(__file__).with_name('inspection.html').read_text()
    (out / 'index.html').write_text(template.replace('__DATA__', json.dumps(items, ensure_ascii=False, separators=(',', ':'))))
