"""Rebuild the original controls from the campaign sources, including peripheral artwork."""
import json
import sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, 'game')
from build_geography import register, hydrography
from geographic_grid import inverse, vectors
from build_extent import BOUNDS, project
from river_widths import WIDTHS, PORTS

folder = Path('build/m38')


class Recording:
    def __init__(self):
        self.rows = []

    def add(self, key, line, width):
        self.rows.append((key, project(np.stack(inverse(*line.T), axis=-1))))


def collect():
    reg, land, paths, channels, *_ = register(folder, False)
    s = Recording()
    hydrography(folder, False, reg, land, paths, channels, s)
    # Only the parts beyond the campaign survey use these source strokes.
    from geographic_grid import forward
    outer = []
    for key, line in vectors(folder, 'rivers_lake_centerlines', False, BOUNDS):
        if not key or len(line) < 2:
            continue
        x, y = forward(line).T
        valid = (x < 0) | (x >= 1352) | (y < 0) | (y >= 1024)
        for a, b in np.flatnonzero(np.diff(np.r_[False, valid, False])).reshape(-1, 2):
            if b - a >= 2:
                outer.append(('outer/' + key, project(line[a:b])))
    return s.rows, outer


def chain(line):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]


def measure(line):
    d = chain(line)
    windows = np.arange(0, d[-1] - 9.999, 2)
    if not len(windows):
        return 0, 0
    t = windows[:, None] + np.arange(21) * .5
    x, y = (np.interp(t, d, axis) for axis in line.T)
    x -= x[:, :1].copy()
    y -= y[:, :1].copy()
    h = np.hypot(x[:, -1:], y[:, -1:])
    v = np.abs(x*y[:, -1:] - y*x[:, -1:]) / np.maximum(h, .001)
    return len(t), int(np.sum((h[:, 0] >= 9.8) & (v.max(axis=1) < .15)))


def parallel(rows):
    # Unit stations, centred tangents and consecutive matched runs.
    samples, directions, indices = [], [], []
    for i, (_, line) in enumerate(rows):
        d = chain(line)
        if d[-1] < 8:
            continue
        xy = np.column_stack([np.interp(np.arange(int(d[-1])+1), d, a) for a in line.T])
        t = np.gradient(xy, axis=0)
        samples.extend(xy)
        directions.extend(t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), .001))
        indices.extend([i]*len(xy))
    xy, t, ids = map(np.asarray, (samples, directions, indices))
    a, b = cKDTree(xy).query_pairs(6, output_type='ndarray').T
    matches = (ids[a] != ids[b]) & (np.abs(np.sum(t[a]*t[b], axis=1)) >= np.cos(np.pi/6))
    pairs = {}
    for i, j in zip(a[matches].tolist(), b[matches].tolist()):
        pairs.setdefault((ids[i], ids[j]), {}).setdefault(i, []).append(j)
    found = []
    for (i, j), m in sorted(pairs.items()):
        ordered = np.array(sorted(m))
        for run in np.split(ordered, np.flatnonzero(np.diff(ordered)>1)+1):
            if len(run) < 9:
                continue
            near = np.array([np.linalg.norm(xy[m[k]]-xy[k], axis=1).min() for k in run])
            found.append(dict(pair=[rows[i][0], rows[j][0]], length=int(len(run)-1),
                              gap=round(float(np.median(near)), 2),
                              ends=xy[run[[0,-1]]].round(2).tolist()))
    return found


if __name__ == '__main__':
    regional, outer = collect()
    rows = regional + outer
    report = []
    for k, line in rows:
        d = np.diff(chain(line))
        report.append(dict(key=k, vertices=len(line), long=int((d>=10).sum()),
                           longest=round(float(max(d)), 3), windows=measure(line)))
    obj = dict(regional=len(regional), outer=len(outer), lines=report, parallel=parallel(rows))
    (folder/'survey.json').write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':'))+'\n')
    print(len(rows), 'surveyed', sum(r['long'] for r in report), 'long segments', len(obj['parallel']), 'pairs')
    for r in obj['parallel']:
        k, t = r['pair']
        if not (k[0].isdigit() or t[0].isdigit() or k.startswith('outer/') or t.startswith('outer/')) and r['gap']>.75:
            print(k,t,r['length'],r['gap'])
