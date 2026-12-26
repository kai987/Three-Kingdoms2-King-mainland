"""Trace each GIS seam once. Opposite rings refer to the same line in reverse."""
from collections import defaultdict
import cv2
import numpy as np
import shapely as sh
from rasterio import features
from relief import origin, names


def curve(src, internal, loop, strength, terrain):
    if not strength or len(src) <= 4 or (not loop and np.array_equal(src[0], src[-1])):
        return src
    # Convolve at fixed distances, not at the irregular vertices of the old grid.
    sigma = (4.6 if internal else 1.15)*strength
    if loop:
        sigma = min(sigma, (len(src)-1)/14)
        if sigma < .45:
            return src
        pad = int(np.ceil(4*sigma))
        pts = np.pad(src[:-1], ((pad, pad+1), (0, 0)), mode='wrap')
        pts = cv2.GaussianBlur(pts[:, None], (1, 2*pad+1), sigma)[pad:-pad, 0]
    else:
        pts = cv2.GaussianBlur(src[:, None], (1, 0), sigma, borderType=cv2.BORDER_REPLICATE)[:, 0]
        t = np.arange(len(src))
        weight = np.minimum(1, np.minimum(t, t[::-1])/max(1, sigma*1.5))
        pts = src + (pts-src)*weight[:, None]
    if internal and terrain is not None and not loop:
        # The finite search band can imprint a straight side. Shift the line
        # by at most one unit towards the locally stronger ridge or channel.
        uv = pts.astype('f4')[:,None]-.5
        def at(x,y):
            return cv2.remap(terrain, uv+np.array([x,y],'f4'), None, cv2.INTER_LINEAR)[:,0].astype(float)
        gradient = np.stack([at(3,0)-at(-3,0), at(0,3)-at(0,-3)], axis=1)
        delta = gradient / (12+np.linalg.norm(gradient,axis=1)[:,None])
        pts += 2*strength*weight[:,None]*cv2.GaussianBlur(delta[:,None],(1,0),2.5)[:,0]
    simple = cv2.approxPolyDP(pts.astype('f4'), (.20 if internal else .22)*strength, loop)[:, 0]
    if loop:
        simple = np.vstack((simple, simple[0]))
    return np.round(simple*16)/16


def trace(z, sites=None, terrain=None):
    # Vertices of degree 3 and 4 must be fixed for every participating face.
    a = np.pad(z, 1)
    nw, ne, sw, se = a[:-1,:-1], a[:-1,1:], a[1:,:-1], a[1:,1:]
    degree = (nw != ne).astype('u1') + (sw != se) + (nw != sw) + (ne != se)
    stride = degree.shape[1]
    joints = (degree >= 3).ravel()
    ids, raw, uses, loops = {}, [], [], []
    def ring(coords, owner):
        p = np.asarray(coords, dtype=int)
        d = np.diff(p, axis=0)
        size = np.abs(d).sum(axis=1)
        start = np.cumsum(size)-size
        delta = np.arange(size.sum())-np.repeat(start, size)
        def flat(xy):
            return xy[:, 0]+xy[:, 1]*stride
        seq = np.repeat(flat(p[:-1]), size) + np.repeat(flat(np.sign(d)), size)*delta
        pivots = np.flatnonzero(joints[seq])
        loop = not len(pivots)
        if loop:
            pivots = [int(seq.argmin())]
        elif len(pivots) == 1:
            pivots = sorted([pivots[0], (pivots[0]+len(seq)//2) % len(seq)])
        refs = []
        cycle = np.concatenate((seq, seq[:pivots[0]+1]))
        for u, v in zip(pivots, [*pivots[1:], len(cycle)-1]):
            edge = cycle[u:v+1]
            forward = edge[0] < edge[-1] or (edge[0] == edge[-1] and edge[1] < edge[-2])
            if not forward:
                edge = edge[::-1]
            key = (edge[0], edge[1])
            if key not in ids:
                ids[key] = len(raw)+1
                raw.append(np.stack([edge % stride, edge // stride], axis=1).astype('f4'))
                loops.append(loop)
                uses.append([])
            ref = ids[key]
            uses[ref-1].append((owner, forward))
            refs.append(ref if forward else -ref)
        return refs
    polygons = defaultdict(list)
    for obj, value in features.shapes(z, mask=z != 0):
        g = sh.geometry.shape(obj)
        # A checkerboard contact can produce a self-touching raster ring.
        parts = [g] if g.is_valid else sh.get_parts(sh.make_valid(g))
        for part in parts:
            assert part.geom_type == 'Polygon'
            owner = names[int(value)]
            polygons[owner].append([ring(r.coords, owner) for r in [part.exterior, *part.interiors]])
    for pair in uses:
        assert len(pair)==1 or (len(pair)==2 and pair[0][1]!=pair[1][1] and pair[0][0]!=pair[1][0])
    # Narrow inlets and islands may not tolerate the nominal smoothing.
    # Reduce only offending chains, retaining identical shared geometry.
    protected = defaultdict(list)
    for site, (_, x, y) in (sites or {}).items():
        protected[site] = sh.MultiPoint((np.array([[x, y], [int((x+312)/2)*2-311,int((y+300)/2)*2-299]])+origin)*2)
    strengths = np.ones(len(raw))
    lines = [None]*len(raw)
    retry = set(range(len(raw)))
    for amount in [.6, .3, 0, None]:
        for i in retry:
            line = curve(raw[i], len(uses[i]) == 2, loops[i], strengths[i], terrain)
            lines[i] = sh.LineString(line) if len(line)>1 else sh.LineString(raw[i])
        retry = set(np.where(~sh.is_simple(lines))[0])
        left, right = sh.STRtree(lines).query(lines, predicate='intersects')
        for i, j in zip(left, right):
            if i < j and not sh.touches(lines[i], lines[j]):
                retry.update([i,j])
        for i, line in enumerate(lines):
            if strengths[i] > 0 and any(site in protected and line.distance(protected[site]) < .8 for site, _ in uses[i]):
                retry.add(i)
        if not retry:
            break
        assert amount is not None, [(i,uses[i],str(lines[i])[:80]) for i in sorted(retry)[:8]]
        for i in retry:
            strengths[i] = amount
    arcs = [(np.asarray(line.coords)/2-origin) for line in lines]
    def path(refs):
        pieces = [arcs[r-1] if r>0 else arcs[-r-1][::-1] for r in refs]
        assert all(np.array_equal(a[-1], b[0]) for a,b in zip(pieces, pieces[1:]+pieces[:1]))
        return np.concatenate([p[:-1] for p in pieces])
    districts = {}
    for name, polys in polygons.items():
        districts[name] = sh.MultiPolygon([sh.Polygon(path(p[0]), [path(r) for r in p[1:]]) for p in polys])
        assert districts[name].is_valid, (name, sh.is_valid_reason(districts[name]))
    assert sh.coverage_is_valid(list(districts.values()))
    return arcs, polygons, districts, uses
