"""Bake relief-aware display curves. Never run path finding during a turn."""
import argparse
import base64
import json
from itertools import groupby
from math import ceil, dist
from pathlib import Path
import re
from struct import unpack
import subprocess
import zlib

from build_atlas_water import surface, W, H, river_lines, curve

GAME = Path(__file__).resolve().parent
OUT = GAME / 'map-corridors.js'
# Start with the registered endpoints, without loading previously baked curves.
SOURCE = """
require('./map-registration.js');
const r=GameMapRegistration, routes=require('./config/route-geometry.json').routes;
const data=require('./data/campaigns/200-01.json');
console.log(JSON.stringify({
 sites:data.cities.map(c=>r.position(c)),
 voyages:Object.values(routes).filter(row=>row.mode==='sea'&&row.parts.length===3)
   .map(row=>[row.parts[1].start,row.parts[1].end]),
 roads:Object.entries(routes).flatMap(([id,row])=>row.parts.filter(p=>p.mode==='land')
   .flatMap(p=>r.path(p.d,row.to).split(/(?=M)/).filter(Boolean).map(d=>[id,d])))
}));
"""

# The points constrain the corridor, not an archaeological survey. Keep the
# two banks, passes, short spurs and existing ferry approaches distinct.
GUIDES = {
    '1029 364:1066 386': [[1041,365],[1054,374],[1061,378]],  # 淮泗南下廣陵
    '1050 427:1066 386': [[1053,416],[1053,405],[1060,392]],
    '1142 456:1154 431': [[1145,445],[1153,437]],  # 吳郡共用海港
    '656 54:738 101': [[678,76],[690,109],[700,119],[707,119],
                        [713,116],[719,111],[730,106]],  # 汾水上游渡口
    '410 97:569 56': [[428,85],[442,77],[456,68],[469,56],[483,51],[499,51],
                       [516,54],[528,49],[548,55]],  # 朔方—五原，沿河套北岸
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
    # Keep the two surveyed crossings from Jiaozhi towards Yulin.
    '387 853:566 792': [[395.6,851],[403.7,847.1],[411.8,843.2],[420.4,841.3],
                         [429.4,841.3],[437.9,839.3],[445.9,836.7],[454.3,834.2],
                         [462,829.9],[469.7,825.6],[477.3,821.3],[487,820.4],
                         [494.6,816.1],[503.3,813.6],[509.2,807.8],[516.9,805.1],
                         [525.5,802.3],[534.2,801.4],[543,800.5],[550.6,797.4],[558.5,795.8]],
    '387 853:370 902': [[375,863],[379,880],[371,891]],
    '567 921:607 927': [[574,926],[589,930],[599,926]],
    '739 754:743 779': [[741,765]],
    '737 796:739 754': [[726,791],[718,776],[722,765]],  # 西江碼頭
    '696 812:709 835': [[701,815],[703,819]],
    '550 807:532 842': [[544,814],[539,820],[531,823]],
    '1141 697:1145 707': [[1144,699],[1146,703]],
    '1127 923:1152 933': [[1133,924],[1146,930]],
    '387 853:419 871': [[399,854],[410,861],[416,867]],
    '370 902:389 907': [[379,904],[385,905]],
    '422 1009:429 1009': [[425,1008]],
    '1142 512:1183 537': [[1150,510],[1164,513],[1170,520],[1171,530],[1177,535]],
}
# Keep surveyed bridge approaches at their tested fords.
FIXED = {'anding:shuofang','shuofang:wuyuan','wuyuan:yunzhong',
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
    water = bytearray(W*H)
    for start, n in json.loads((GAME/'map-source/atlas-water.json').read_text())['spans']:
        water[start:start+n] = bytes([3])*n
    for i in surface()[0]:
        water[i] = 50

    def sample(point):
        x,y = point
        x,y = min(1351,max(0,round(x))),min(1023,max(0,round(y)))
        i = (y//2)*W+x//2
        return heights[y*1352+x], water[i]
    return sample, water


def label_costs(water, paths):
    """One four-unit tile per 2x2 group. Prefer dry ground off the road."""
    width = W//2
    costs = bytearray(width*(H//2))
    for i, cover in enumerate(water):
        if cover:
            y,x = divmod(i,W)
            costs[y//2*width+x//2] += 1 if cover == 50 else 3
    roads = {int(y//4)*width+int(x//4) for path in paths for x,y in resample(path,2)}
    for i in roads:
        costs[i] += 3
    # High nibble = cost, low nibble = length minus one.
    runs = bytearray()
    for cost, group in groupby(costs):
        n = len(list(group))
        while n:
            count = min(16,n)
            runs.append(cost*16+count-1)
            n -= count
    return dict(width=width,height=H//2,step=4,runs=base64.b64encode(runs).decode('ascii'))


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


def shared_lanes(voyages):
    """Join legacy and exploration ports to the same named fairways as fleets.
    The map reuses a stroke in either direction. No extra embarking or stops.
    """
    from maritime_network import navigator, passage, sea_graph
    pin, sail = navigator()
    graph = sea_graph()
    # Canonical port -> displayed pier and nearest trunk junction.
    ports = {
        (1188,144): ([1188,144], 'east'), (1112,208): ([1113,205], 'donglai'),
        (1048,233): ([1047,229], 'beihai'), (1283,201): ([1283,203], 'daifang'),
        (552,868): ([567,921], 'west_gate'), (1120,688): ([1141,697], 'fujian'),
        (796,824): ([743,779], 'pearl'), (716,852): ([709,835], 'maoming'),
        (532,844): ([532,842], 'hepu'), (452,876): ([419,871], 'jiaozhi'),
        (1056,140): ([1056,140], 'liaoxi'), (992,184): ([992,184], 'west'),
        (1056,308): ([1056,308], 'shoal'), (1248,156): ([1248,156], 'lelang'),
        (1176,428): ([1154,431], 'wujun'), (1148,568): ([1151,569], 'wenzhou'),
        (1188,536): ([1183,537], 'kuaiji'), (400,908): ([389,907], 'jiaozhi'),
        (436,996): ([429,1009], 'jiaozhi'),
    }
    # Round promontories inshore. Keep strait and open-island crossings.
    guides = {
        ('shandong','islands'): [(1177,254),(1151,264)],
        ('islands','shoal'): [(1129,282),(1091,302)],
        ('jiangsu','banks'): [(1093,371)],
        ('delta','zhoushan'): [(1191,445)],
        ('xindu','zhoushan'): [(1160,479),(1188,476)],
        ('zhoushan','zhejiang'): [(1221,485),(1206,504)],
        ('zhejiang','wenzhou'): [(1193,549),(1176,568)],
        ('fujian','quanzhou'): [(1099,659)],
        ('tonkin','jiaozhi'): [(475,882),(443,879)],
        ('quanzhou','shan'): [(1039,715),(1011,727)],
        ('shan','south'): [(952,765),(914,776)],
        ('south','pearl'): [(841,798),(810,811)],
        ('pearl','maoming'): [(753,835),(728,850)],
    }

    def join(points):
        path = []
        for a, b in zip(points, points[1:]):
            path.extend(sail(pin(*a), pin(*b))[int(bool(path)):])
        if len(path)<2:
            return points
        path[0],path[-1] = points[0],points[-1]
        return path

    paths, refs = [], {}

    def key(a,b):
        return ':'.join(' '.join(map(str, p)) for p in (a,b))

    def register(path):
        if path[0]==path[-1]:
            return []
        forward,reverse = key(path[0],path[-1]),key(path[-1],path[0])
        if reverse in refs:
            return [-i for i in reversed(refs[reverse])]
        if forward not in refs:
            paths.append(path)
            refs[forward] = [len(paths)]
        return refs[forward]

    # Keep the catalog keys as aliases, including at river/sea transfers.
    chart = json.loads((GAME/'config/river-bends-29.json').read_bytes())['display']
    shore = {'shoal':[1079,329], 'jiangsu':[1087,355], 'banks':[1103,387],
             'kuaiji':[1183,537], 'jiaozhi':[419,871], 'quanzhou':[1063,683],
             'delta':[1143,405], 'wujun':[1154,431], 'xiapi':chart['huai:old-mouth'][-1],
             'danyang':chart['estuary'][-1]}
    for a, row in graph.items():
        for b, original in row.items():
            if (b,a) in guides or (a,b) not in guides and (a>b or not {a,b} & shore.keys()):
                continue
            lane = join([shore.get(a, original[0]), *guides.get((a,b), ()), shore.get(b, original[-1])])
            graph[a][b], graph[b][a] = lane, lane[::-1]
            if original[0] != lane[0] or original[-1] != lane[-1]:
                refs[key(original[0],original[-1])] = register(lane)
    # The old Nanhai quay joins halfway along the westward trunk.
    # Split that stroke once and cancel retracing across the junction.
    pearl = graph['pearl']['maoming']
    fork = min(range(len(pearl)), key=lambda i: dist(pearl[i], (747,835)))
    left,right = register(pearl[:fork+1]), register(pearl[fork:])
    refs[key(pearl[0],pearl[-1])] = left+right
    for row in graph.values():
        for lane in row.values():
            register(lane)
    access = {}
    for port,(pier,name) in ports.items():
        junction = next(iter(graph[name].values()))[0]
        via = {(796,824): [[743,801],[747,822]], (436,996): [[427,976],[403,949],[405,910]]}.get(port,[])
        if port==(796,824):
            access[port] = register(join([pier,*via,pearl[fork]])) + [-left[0]]
        else:
            access[port] = register(join([pier,*via,junction]))
    for start,end in voyages:
        a,b = tuple(start),tuple(end)
        if key(a,b) in refs or key(b,a) in refs:
            continue
        if a not in ports or b not in ports:
            # Direct Taiwan–Luzon crossing via the Batanes channel.
            assert (a,b)==((1120,688),(1134,925)), (a,b)
            refs[key(a,b)] = register(join([[1141,697],[1109,758],[1143,820],[1127,923]]))
            continue
        names = passage(graph,ports[a][1],ports[b][1])
        route = list(access[a])
        for u,v in zip(names,names[1:]):
            route.extend(register(graph[u][v]))
        route.extend(-i for i in reversed(access[b]))
        links = []
        for signed in route:
            if links and links[-1]==-signed:
                links.pop()
            else:
                links.append(signed)
        refs[key(a,b)] = links
    return dict(paths=paths,refs=refs)


def navigable_streams():
    """Bind new channels to the same knots as the water mask."""
    from maritime_network import NETWORK, channels
    spec = channels()
    lines = river_lines()
    keys = {k for _, _, _, ids, _ in NETWORK['rivers'] for k in ids}
    keys.update(k for ids in NETWORK['outlets'].values() for k in ids)
    for name in sorted(keys):
        if name.startswith('yangtze:'):
            continue
        if name in spec['unserved']:
            points = spec['unserved'][name]
            knots = spec['display'].get(name,points)
        else:
            water, a, b = name.split(':')
            i, j = sorted((int(a), int(b)))
            full = spec['tributaries'][water][3]
            points = full[i:j+1]
            knots = spec['display'].get(water,full)[i:j+1]
        end = points[-1]
        # The sailing survey snaps coastal ports to the middle of a sea cell.
        if name in ('huai:old-mouth','estuary:0:2'):
            end = [v//2*2+1 for v in end]
        key = ':'.join(' '.join(map(str, p)) for p in (points[0],end))
        lines[key] = knots
    return lines


def build():
    data = json.loads(subprocess.check_output(['node','-e',SOURCE],cwd=GAME))
    sample, water = terrain()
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
    for key,knots in navigable_streams().items():
        samples = [[round(x,2),round(y,2)] for x,y in list(curve(knots))[2:-2:3]]
        rendered[key] = [knots[0],*samples,knots[-1]]
    # Splitting the Qiantang at a dock must preserve the tangent at either
    # side. Sample the original river before taking its navigable subranges.
    qian = json.loads((GAME/'config/atlas-28.json').read_bytes())['rivers']['qian'][3]
    channel = list(curve(qian))
    for a, b in ((3, 6), (6, 7), (7, 8)):
        start, end = qian[a], qian[b]
        key = ':'.join(' '.join(map(str, p)) for p in (start,end))
        first = channel.index(tuple(start))
        last = channel.index(tuple(end)) if end != qian[-1] else len(channel)-1
        rendered[key] = [start, *[[round(x,2), round(y,2)] for x,y in channel[first+2:last-2:3]], end]
    rivers = json.dumps(rendered,separators=(',',':'))
    costs = label_costs(water, (atlas.get(k,pts) for k,pts in strokes.items()))
    return ('// Generated by build_road_atlas.py\n'
            'globalThis.GameMapCorridors='+json.dumps(atlas,separators=(',',':'))+';\n'
            'globalThis.GameMapSeaLanes='+json.dumps(shared_lanes(data['voyages']),separators=(',',':'))+';\n'
            'globalThis.GameMapRivers='+rivers+';\n'
            'globalThis.GameMapLabelCosts='+json.dumps(costs,separators=(',',':'))+';\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    result = build()
    if parser.parse_args().check:
        if OUT.read_text() != result:
            raise SystemExit('stale map-corridors.js')
    else:
        OUT.write_text(result)
