"""Compile downstream control lines and lake shores for the display layers only."""
import argparse
import base64
import hashlib
import json
from math import floor, hypot
from pathlib import Path

from build_portrait_manifest import png_pixels

ROOT = Path(__file__).resolve().parent
SPEC = ROOT / 'config/atlas-28.json'
OUT = ROOT / 'map-source/atlas-water.json'
W, H = 676, 512


def curve(points):
    """Interpolate through every control point, sampling at half-unit spacing."""
    p = [points[0], *points, points[-1]]
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        n = int(hypot(c[0]-b[0], c[1]-b[1])*2)+1
        for i in range(n):
            t = i/n
            yield tuple(b0+.5*t*((c0-a0)+t*((2*a0-5*b0+4*c0-d0)+t*(3*(b0-c0)+d0-a0)))
                        for a0,b0,c0,d0 in zip(a,b,c,d))
    yield points[-1]


def stroke(points, width):
    cells = set()
    for x, y in curve(points):
        for j in range(max(0, floor(y/2)-2), min(floor(y/2)+3,H)):
            for i in range(max(0, floor(x/2)-2), min(floor(x/2)+3,W)):
                if (2*i+1-x)**2+(2*j+1-y)**2 <= (width/2)**2:
                    cells.add(j*W+i)
    # Fill corner-only contacts so that even a narrow stream carries
    # through both the climate mask and the interpolated shoreline.
    for p in sorted(cells):
        for side in (-1,1):
            if 0 <= p%W+side < W and p+W+side in cells and p+side not in cells and p+W not in cells:
                cells.add(p+side)
    return cells


def lake(points):
    cells = set()
    for y in range(1, H*2, 2):
        hits = sorted(ax+(y-ay)*(bx-ax)/(by-ay)
                      for (ax,ay),(bx,by) in zip(points,points[1:]+points[:1])
                      if (ay>y)!=(by>y))
        for x0,x1 in zip(hits[::2], hits[1::2]):
            cells.update(y//2*W+i for i in range(W) if x0<=i*2+1<x1)
    return cells


def spans(cells):
    result = []
    for p in sorted(cells):
        if result and p == sum(result[-1]) and p%W:
            result[-1][1] += 1
        else:
            result.append([p,1])
    return result


def surface():
    data = json.loads((ROOT/'map-relief.js').read_text().split('=',1)[1].strip(' ;\n'))
    costs = bytes(v>>6 for v in base64.b64decode(data['runs']) for _ in range((v&63)+1))
    assert len(costs) == W*H
    _, img = png_pixels((ROOT/'map-source/hydrology-ground.png').read_bytes(), (W*2,H*2))
    sea = {i for i,c in enumerate(costs) if not c}
    old = {i for i in range(len(costs)) if i not in sea and
           img[(k:=8*((i//W)*2*W+i%W)):k+3] in (b'\x00\x2a\xf8', b'\x21\x45\xff')}
    return sea,old


def connected(cells):
    if not cells:
        return False
    rest = cells.copy()
    todo = [rest.pop()]
    while todo:
        p = todo.pop()
        for d in (-W-1,-W,-W+1,-1,1,W-1,W,W+1):
            q = p+d
            if q in rest and abs(q%W-p%W)<=1:
                rest.remove(q)
                todo.append(q)
    return not rest


def build():
    spec = json.loads(SPEC.read_bytes())
    southern = json.loads((ROOT/'config/southern-29.json').read_bytes())
    spec['rivers'].update(southern['rivers'])
    sea,old = surface()
    drawn = {key:lake(pts) for key,(_,pts) in spec['lakes'].items()}
    for key,(_,_,width,pts) in spec['rivers'].items():
        drawn[key] = stroke(pts,width)
    for key, cells in drawn.items():
        if not connected(cells-sea):
            raise ValueError('disconnected '+key)
    for key,(_,outlet,_,pts) in spec['rivers'].items():
        x,y = pts[-1]
        target = sea if outlet=='sea' else drawn.get(outlet,old)
        if outlet=='edge':
            assert x==0
        elif outlet=='south_edge':
            assert y==H*2-1
        elif y//2*W+x//2 not in target or not (drawn[key]&target):
            raise ValueError('bad outlet '+key)
    extra = set.union(*drawn.values()) - sea - old
    return dict(sha256=hashlib.sha256(SPEC.read_bytes()).hexdigest(),
                lakes=len(spec['lakes']),rivers=len(spec['rivers']),additional=len(extra),
                spans=spans(extra))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    result = build()
    raw = json.dumps(result,separators=(',',':'))+'\n'
    if parser.parse_args().check:
        if not OUT.exists() or OUT.read_text()!=raw:
            raise SystemExit('Rebuild atlas-water.json')
    else:
        OUT.write_text(raw)
    print(json.dumps({k:v for k,v in result.items() if k!='spans'}))
