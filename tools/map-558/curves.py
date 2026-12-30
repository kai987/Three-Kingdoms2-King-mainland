"""Compile the visual layer, never rewrite a survey coordinate or ownership ring."""
from pathlib import Path
import json
import cv2
import numpy as np
import rasterio
from scipy.ndimage import gaussian_filter1d, minimum_filter1d

cv2.setNumThreads(1)
source = Path('docs/verification/map-554/water.tif')
target = Path('game/map-border-curves.js')
percent = json.loads(Path('gis/map-contract.json').read_text())['survey']['smoothingPercent']
assert type(percent) is int and 0 < percent <= 100


def register():
    def read(name):
        return json.loads(Path(f'game/map-{name}.js').read_text().split('=', 1)[1].strip(';\n'))
    data, island = read('survey'), read('zhouhu')
    data['arcs'].append(island['arc'])
    for cities in data['dates'].values():
        cities['zhouhu'] = len(data['shapes'])
    data['shapes'].append([[[len(data['arcs'])]], island['area'], island['runs']])
    return data


def coast_mask():
    # The same five open-sea seeds and 1/2-unit grid as Map 5.56. Buffer
    # the coast so a curve approaching an estuary slows down on both sides.
    disk = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*n+1, 2*n+1))
    water = np.zeros((4200,4368), 'u1')
    with rasterio.open(source) as src:
        for y in range(0,len(water),100):
            pixels = src.read(1, window=((4*y,4*y+400),(0,17472)))
            water[y:y+100] = pixels.reshape(100,4,-1,4).sum(axis=(1,3)) >= 8
    sea = cv2.erode(water, disk(10))
    for x,y in [(1620,750),(355,1100),(1780,260),(1180,790),(1050,1180)]:
        seed = ((x+312)*2,(y+300)*2)
        if sea[seed[1], seed[0]] == 1:
            cv2.floodFill(sea,None,seed,2)
    sea = (sea == 2).astype('u1')
    for _ in range(11):
        sea = cv2.dilate(sea,disk(1)) & water
    assert sea.sum() > 4_000_000
    return cv2.dilate(sea,disk(6))


def coastal(points, mask):
    x,y = ((points+[312,300])*2).astype(int).T
    return mask[y.clip(0,len(mask)-1), x.clip(0,mask.shape[1]-1)] != 0


def samples(points, step):
    dist = np.r_[0,np.linalg.norm(np.diff(points,axis=0),axis=1).cumsum()]
    t = np.linspace(0,dist[-1],max(2,int(np.ceil(dist[-1]/step))+1))
    return np.column_stack([np.interp(t,dist,c) for c in points.T])


def fit(p):
    # Cubic Hermite segments. Subdivide only where a single cubic misses
    # the band. Reversing the complete control list gives the opposite face.
    tangent = np.gradient(p,axis=0)
    controls = [p[0]]
    todo = [(0,len(p)-1)]
    while todo:
        a,b = todo.pop()
        v,w = p[a]+tangent[a]*((b-a)/3), p[b]-tangent[b]*((b-a)/3)
        if b>a+1:
            t = np.arange(1,b-a)[:,None]/(b-a)
            u = 1-t
            delta = u**3*p[a]+3*u*u*t*v+3*u*t*t*w+t**3*p[b]-p[a+1:b]
            errors = (delta**2).sum(axis=1)
            if errors.max() > .045**2:
                mid = (a+b)//2
                todo.extend([(mid,b),(a,mid)])
                continue
        controls.extend([v,w,p[b]])
    return np.rint(np.array(controls)*64).astype(int).ravel().tolist()


def samples_for_curve(points, mask):
    if len(points)<3:
        return
    v = np.diff(points,axis=0)
    unit = v/np.linalg.norm(v,axis=1)[:,None]
    # Keep already flowing arcs, tiny islands and straight segments intact.
    if (unit[:-1]*unit[1:]).sum(axis=1).min() > .86:
        return
    p = samples(points,.125)
    if len(p)<33 or (len(p)<65 and np.array_equal(p[0],p[-1])):
        return
    shore = coastal(p,mask)
    # Arclength, not vertex index. Odd reflection fixes both endpoints,
    # including junctions shared by three or four neighbours.
    def soften(sigma):
        n = int(np.ceil(sigma*4))
        padded = np.pad(p,((n,n),(0,0)),mode='reflect',reflect_type='odd')
        return gaussian_filter1d(padded,sigma,axis=0)[n:-n]-p
    weight = gaussian_filter1d(shore.astype(float),10)[:,None]
    delta = (1-weight)*soften(15) + weight*soften(3.4)
    # Ease into protected bends, without clipping each vertex separately.
    limit = np.where(shore,.19,.85)
    gain = np.minimum(1,limit/np.maximum(.001,np.linalg.norm(delta,axis=1)))
    gain = gaussian_filter1d(minimum_filter1d(gain,13),3)
    result = p+delta*gain[:,None]
    result[[0,-1]] = points[[0,-1]]
    return p, result


def controls_at(p, soft, level):
    # Scale the constrained displacement before fitting, not the control points.
    return fit(soft if level == 100 else p + (soft-p)*(level/100))


def curve(points, mask):
    pair = samples_for_curve(points, mask)
    if pair is not None:
        return controls_at(*pair, percent)


def compile_arcs(arcs, mask, base=0):
    return {str(ref): c for ref, raw in enumerate(arcs, base+1)
            if (c := curve(np.array(raw).reshape(-1,2)/32, mask))}


def refresh_extension(name, mask):
    # Regional packs embed controls alongside their own survey geometry.
    path = Path(f'game/map-{name}.js')
    text = path.read_text()
    data = json.loads(text.split('=', 1)[1].strip(';\n'))
    edits = compile_arcs(data['arcs'], mask, data['base'])
    assert edits.keys() == data['curves'].keys(), name
    old = json.dumps(data['curves'], separators=(',', ':'))
    assert text.count(old) == 1
    path.write_text(text.replace(old, json.dumps(edits, separators=(',', ':'))))
    print(name, len(edits), 'curves')


if __name__ == '__main__':
    mask = cv2.dilate(coast_mask(),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
    edits = compile_arcs(register()['arcs'], mask)
    print(percent, '%',len(edits),'curves',sum((len(c)-2)//6 for c in edits.values()),'cubics')
    for region in ('india', 'silk-road'):
        refresh_extension(region, mask)
    target.write_text('// Generated by tools/map-558/curves.py. Absolute cubic controls at 1/64 unit.\n'
                      'globalThis.GameBorderCurves='+json.dumps(edits,separators=(',',':'))+';\n')
