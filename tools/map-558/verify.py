"""Read back the actual packed cubic commands, independently of the fitter."""
from collections import Counter
import sqlite3
import shapely as sh
from curves import Path, np, json, register, coast_mask, coastal, samples, target

out = Path('build/m558')
out.mkdir(exist_ok=True,parents=True)
atlas = register()
mask = coast_mask()
packed = json.loads(target.read_text().split('=',1)[1].strip(';\n'))
original, display = [], []


def flatten(ctrl):
    points = np.array(ctrl).reshape(-1,2)/64
    assert len(points)%3 == 1
    a,b,c,d = (points[i:i+len(points)-1:3] for i in range(4))
    # Uniform parameter spacing, doubled until each chord's deviation
    # bound (maximum second derivative / 8n²) is below 0.001 map unit.
    n = 8
    while .75*max(np.linalg.norm(a-2*b+c,axis=1).max(),np.linalg.norm(b-2*c+d,axis=1).max())/n**2 > .001:
        n *= 2
    t = np.arange(n)[None,:,None]/n
    u = 1-t
    curves = u**3*a[:,None]+3*u*u*t*b[:,None]+3*u*t*t*c[:,None]+t**3*d[:,None]
    return np.vstack([curves.reshape(-1,2),d[-1]])


def deviation(points, line):
    p = np.concatenate([points,samples(points,.0625)])
    dist = sh.distance(sh.points(p),line)
    return np.array([dist.max(),dist[coastal(p,mask)].max(initial=0)])


def turns(points):
    v = np.diff(samples(points,.5),axis=0)
    return np.degrees(abs(np.diff(np.unwrap(np.arctan2(v[:,1],v[:,0])))).sum())


rows = ['ref\tcurved\tmax_error\tcoastal_error\tturns_raw_deg\tturns_smooth_deg']
err = []
for ref, raw in enumerate(atlas['arcs'],1):
    p = np.array(raw).reshape(-1,2)/32
    c = packed.get(str(ref))
    q = flatten(c) if c else p
    assert np.array_equal(p[[0,-1]],q[[0,-1]]),ref
    original.append(p)
    display.append(q)
    line = sh.LineString(q)
    assert line.is_simple,ref
    dist = np.maximum(deviation(q,sh.LineString(p)),deviation(p,line)) if c else np.zeros(2)
    err.append(dist)
    a,b = turns(p),turns(q)
    assert b<=a+.001,(ref,a,b)
    rows.append(f'{ref}\t{int(bool(c))}\t{dist[0]:.6f}\t{dist[1]:.6f}\t{a:.3f}\t{b:.3f}')
(out/'arcs.tsv').write_text('\n'.join(rows)+'\n')
print('pinned arcs',len(rows)-1,'curved',len(packed),'max error / coast',np.max(err,axis=0),'at',np.argmax(err,axis=0)+1,flush=True)
# Bidirectional samples at most 1/32 unit from any chord point.
assert (np.max(err,axis=0)+.001+.03125 <= [1,.32]).all()
for ref in [587,601,621]:
    a,b = turns(original[ref-1]),turns(display[ref-1])
    print('staircase',ref,round(a,2),round(b,2),round(100*(1-b/a),2),'%')
    assert b <= .7*a


def shapes(arcs):
    def ring(refs):
        seq = [arcs[abs(i)-1][::1 if i>0 else -1] for i in refs]
        assert all(np.array_equal(p[-1],q[0]) for p,q in zip(seq,seq[1:]+seq[:1]))
        return sh.Polygon(np.concatenate([p[:-1] for p in seq]))
    return [sh.symmetric_difference_all([ring(r) for r in rings]) if len(rings)>1 else ring(rings[0])
            for rings,_,_ in atlas['shapes']]


def signature(g):
    return len(sh.get_parts(g)),sum(len(p.interiors) for p in sh.get_parts(g))


before, after = shapes(original),shapes(display)
for i,(p,q) in enumerate(zip(before,after)):
    assert q.is_valid and signature(q)==signature(p),(i,sh.is_valid_reason(q))
db = sqlite3.connect('file:docs/verification/map-556/survey.gpkg?mode=ro',uri=True)
rows = ['epoch\tseats\tunique_arcs\tcomponents\tholes']
checked = {}
seats = 0
for epoch, cities in atlas['dates'].items():
    pts = {k:(x,y) for k,x,y in db.execute('select site,x,y from district_index where epoch=?',(int(epoch),))}
    pts['zhouhu'] = json.loads(Path('game/map-zhouhu.js').read_text().split('=',1)[1].strip(';\n'))['site'][0]
    assert cities.keys()==pts.keys()
    for name,v in cities.items():
        assert after[v].contains(sh.Point(pts[name])),(epoch,name)
        seats += 1
    key = tuple(sorted(cities.values()))
    if key not in checked:
        refs = Counter(i for v in key for ring in atlas['shapes'][v][0] for i in ring)
        assert max(refs.values())==1
        ids = sorted(set(map(abs,refs)))
        lines = [sh.LineString(display[j-1]) for j in ids]
        assert sh.is_simple(sh.MultiLineString(lines)),epoch
        parts = [after[i] for i in key]
        assert sh.coverage_is_valid(parts),epoch
        shape = sh.union_all(parts)
        assert shape.is_valid and abs(shape.area-sum(p.area for p in parts))<.0001,(epoch,sh.is_valid_reason(shape),shape.area-sum(p.area for p in parts))
        assert signature(shape)==signature(sh.union_all([before[i] for i in key])),(epoch, signature(shape))
        checked[key] = [len(ids),*signature(shape)]
    rows.append('\t'.join(map(str,[epoch,len(cities),*checked[key]])))
(out/'topology.tsv').write_text('\n'.join(rows)+'\n')
print('dates',len(rows)-1,'layouts',len(checked),'seats',seats,'all valid')
assert (len(rows)-1,seats)==(30,6340)
