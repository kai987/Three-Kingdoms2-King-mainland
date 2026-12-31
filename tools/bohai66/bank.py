"""Read-only comparisons inside the southern mouth using the installed mask."""
import json
from pathlib import Path
from math import floor, dist
from scipy.ndimage import distance_transform_edt
from check import d, mask, cells, wet
from measure import survey

out = Path('docs/verification/bohai66')
line = d['paths']['941,165:992,184'][1]
a, b = line[0], line[-1]
x0, y0 = 1159, 331
crop = mask[(y0+300)*8:(y0+300+24)*8, (x0+312)*8:(x0+312+27)*8]
margin = distance_transform_edt(crop)/8
assert set(crop.flatten()) == {0, 1}


def cell(p):
    return floor((p[1]-y0)*8), floor((p[0]-x0)*8)


def offset(f):
    # Corresponding vertices on the straight chord, both endpoints locked.
    return [[(1-f)*v+f*(lo+(hi-lo)*i/(len(line)-1))
             for v,lo,hi in zip(p,a,b)] for i,p in enumerate(line)]


def data(name, ps):
    samples = list(cells(ps))
    assert dist(ps[0], a) < 1e-8 and dist(ps[-1], b) < 1e-8
    assert all(crop[cell(p)] == wet(p) for p in samples)
    dry = [p for p in samples if not wet(p)]
    return dict(name=name, points=ps, km=round(survey.segment(ps,False)[0],4),
                intervals=len(samples), dry=dry,
                clearance=round(float(min(margin[cell(p)] for p in samples)),4))


cases = [data('现有航线', line), data('偏南试线', offset(.5)), data('直连两端', [a,b])]
assert [len(c['dry']) for c in cases] == [0,0,2]
# Run-length encode only the source water cells for the offline map.
rows = []
for j,row in enumerate(crop):
    start = None
    for i,value in enumerate([*row,0]):
        if value and start is None:
            start = i
        if not value and start is not None:
            rows.append([start,j,i-start])
            start = None
result = dict(x=x0,y=y0,water=rows,lines=cases,port=d['ports']['bohai@941,165'][0])
(out/'bank.js').write_text('const bank='+json.dumps(result,ensure_ascii=False,separators=(',',':'))+';\n')
for item in cases:
    print(item['name'],item['km'],item['intervals'],item['clearance'],item['dry'])
