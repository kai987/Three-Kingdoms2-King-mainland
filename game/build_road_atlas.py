"""Bake relief-aware display curves. Never run path finding during a turn."""
import argparse
import json
from math import ceil, dist
from pathlib import Path
import re
from struct import unpack
import subprocess
import zlib

from build_atlas_water import surface, W, river_lines, curve

GAME = Path(__file__).resolve().parent
OUT = GAME / 'map-corridors.js'
# Start with the registered endpoints, without loading previously baked curves.
SOURCE = """
require('./map-registration.js');
const r=GameMapRegistration, routes=require('./config/route-geometry.json').routes;
const data=require('./data/campaigns/200-01.json');
console.log(JSON.stringify({
 sites:data.cities.map(c=>r.position(c)),
 roads:Object.entries(routes).flatMap(([id,row])=>row.parts.filter(p=>p.mode==='land')
   .flatMap(p=>r.path(p.d,row.to).split(/(?=M)/).filter(Boolean).map(d=>[id,d])))
}));
"""

# The points constrain the corridor, not an archaeological survey. Keep the
# two banks, passes, short spurs and existing ferry approaches distinct.
GUIDES = {
    '576 299:650 308': [[589,294],[605,298],[617,304],[633,305]],  # 蒲坂
    '691 503:707 437': [[681,491],[675,478],[681,466],[697,455]],  # 當陽
    '650 308:664 305': [[657,302]],
    '664 305:732 306': [[676,298],[693,295],[708,301],[720,301]],
    '664 305:698 310': [[677,302],[689,305]],
    '698 310:733 266': [[711,301],[716,284],[728,278]],
    '643 334:695 346': [[658,335],[670,343],[683,342]],
    '650 308:643 334': [[644,316],[647,324]],
    '420 341:421 411': [[406,349],[388,365],[391,379],[399,390],[400,402]],  # 陳倉
    '421 411:497 336': [[442,402],[448,390],[465,383],[467,369],[484,359],[486,345]],
    '360 414:315 433': [[350,421],[336,420],[329,428]],
    '315 433:294 462': [[310,442],[299,446],[302,455]],
    '250 402:214 502': [[221,412],[208,429],[199,448],[205,461],[196,482]],  # 陰平
    '798 184:750.5 192.5': [[788,182],[778,189],[764,185]],
    '387 853:370 902': [[375,863],[379,880],[371,891]],
    '567 921:607 927': [[574,926],[589,930],[599,926]],
    '739 754:743 779': [[741,765]],
    '737 796:739 754': [[726,791],[718,776],[722,765]],  # 西江碼頭
    '696 812:709 835': [[701,815],[703,819]],
    '550 807:532 842': [[544,814],[539,820],[531,823]],
    '1132 696:1145 707': [[1137,697],[1140,702]],
    '1132 923:1152 933': [[1142,924],[1146,930]],
}
# Keep surveyed bridge approaches at their tested fords.
FIXED = {'anding:shuofang','shuofang:wuyuan','wuyuan:yunzhong','yanmen:yunzhong',
         'bajun:zangke','fuling:zangke','changsha:jiangxia'}


def resample(points, step):
    lengths = [dist(a,b) for a,b in zip(points,points[1:])]
    total = sum(lengths)
    yield points[0]
    n = max(1, ceil(total/step))
    for k in range(1,n):
        t = k*total/n
        i = 0
        while t > lengths[i]:
            t -= lengths[i]
            i += 1
        yield [a+(b-a)*t/lengths[i] for a,b in zip(points[i],points[i+1])]
    yield points[-1]


def terrain():
    raw = zlib.decompress((GAME/'map-source/regional-metres.zlib').read_bytes())
    heights = unpack(f'<{1352*1024}H',raw)
    sea, _ = surface()
    water = set()
    for start, n in json.loads((GAME/'map-source/atlas-water.json').read_text())['spans']:
        water.update(range(start,start+n))

    def sample(point):
        x,y = point
        x,y = min(1351,max(0,round(x))),min(1023,max(0,round(y)))
        i = (y//2)*W+x//2
        return heights[y*1352+x], 50 if i in sea else 3 if i in water else 0
    return sample


def trace(points, sample, cities):
    """Dynamic program over narrow cross-sections of the original polyline."""
    guide = list(resample(points,9))
    near = [c for c in cities if c not in (points[0],points[-1]) and
            any(dist(c,p)<21 for p in guide)]
    previous = [(0,0,[guide[0]])]
    for i,p in enumerate(guide[1:],1):
        last = i == len(guide)-1
        a,b = guide[i-1],guide[min(i+1,len(guide)-1)]
        span = max(1,dist(a,b))
        layer = []
        for delta in ([0] if last else range(-8,9,2)):
            target = p if last else [round(p[0]+delta*(a[1]-b[1])/span,1),
                                     round(p[1]+delta*(b[0]-a[0])/span,1)]
            bias = .065*delta**2 + sum(max(0,11-dist(c,target)) for c in near)
            best = None
            for cost,offset,path in previous:
                start = path[-1]
                cost += bias + dist(start,target) + .09*(delta-offset)**2
                height,_ = sample(start)
                for t in (.25,.5,.75,1):
                    h,wet = sample([x+(u-x)*t for x,u in zip(start,target)])
                    cost += wet + abs(h-height)*.022 + h*.001
                    height = h
                if best is None or cost < best[0]:
                    best = cost,delta,path+[target]
            layer.append(best)
        previous = layer
    return previous[0][2]


def build():
    data = json.loads(subprocess.check_output(['node','-e',SOURCE],cwd=GAME))
    sample = terrain()
    strokes, locked, atlas = {}, set(), {}
    for tag,d in data['roads']:
        vertices = re.findall(r'[\d.]+ [\d.]+',d)
        a,b = vertices[0],vertices[-1]
        key = ':'.join(sorted([a,b]))
        if ':'.join(tag.split(':')[:2]) in FIXED:
            locked.add(key)
        if a>b:
            vertices.reverse()
        strokes.setdefault(key,[[float(v) if '.' in v else int(v) for v in p.split()] for p in vertices])
    guides = {}
    for name,via in GUIDES.items():
        a,b = name.split(':')
        guides[':'.join(sorted([a,b]))] = via if a<b else via[::-1]
    missing = guides.keys()-strokes.keys()
    if missing:
        raise ValueError(sorted(missing))
    for key,pts in sorted(strokes.items()):
        if key in guides:
            atlas[key] = [pts[0],*guides[key],pts[-1]]
        elif key not in locked and dist(pts[0],pts[-1]) >= 24:
            atlas[key] = trace(pts,sample,data['sites'])
    print(json.dumps(dict(strokes=len(strokes),guided=len(guides),traced=len(atlas)-len(guides))))
    # Ship lanes follow the exact same spline as the compiled water grid.
    rendered = {}
    for key,knots in river_lines().items():
        samples = [[round(x,2),round(y,2)] for x,y in list(curve(knots))[2:-2:3]]
        rendered[key] = [knots[0],*samples,knots[-1]]
    rivers = json.dumps(rendered,separators=(',',':'))
    return '// Generated by build_road_atlas.py\nglobalThis.GameMapCorridors='+json.dumps(atlas,separators=(',',':'))+';\nglobalThis.GameMapRivers='+rivers+';\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    result = build()
    if parser.parse_args().check:
        if OUT.read_text() != result:
            raise SystemExit('stale map-corridors.js')
    else:
        OUT.write_text(result)
