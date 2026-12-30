"""Build the Map 2.16 geographic presentation from surveys and saved-route keys."""
import argparse
from base64 import b64encode
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zlib
import numpy as np
from scipy.ndimage import distance_transform_edt, maximum_filter, minimum_filter
from scipy.spatial import cKDTree

from build_atlas_water import historic_lakes, spans
from geographic_grid import (GAME, SOURCE, PROJECTION, H, W, forward, elevations,
                             polygon, shore, vectors)
from geographic_routes import (Registration, approaches, endpoints, key, parse,
                               cells, route, sea_mask, sea_nodes, simplify, stroke)


def config(name):
    return json.loads((GAME/'config'/(name+'.json')).read_bytes())


def encode(array,bits):
    raw = array.ravel()
    ends = np.r_[0,np.flatnonzero(np.diff(raw))+1,len(raw)]
    out = bytearray()
    for a,b in zip(ends,ends[1:]):
        for i in range(a,b,1<<bits):
            out.append((int(raw[a])<<bits)+min(b-i,1<<bits)-1)
    return b64encode(out).decode()


def nearby(mask,points):
    xy = np.argwhere(mask)[:,::-1]*2+1
    tree = cKDTree(xy)
    return {k:(p if mask[int(p[1]//2),int(p[0]//2)] else xy[tree.query(p)[1]].astype(float))
            for k,p in points.items()}


def surveyed_branches(natural, reaches, yellow, yangtze):
    """Resolve inherited strokes that crossed a divide after registration.

    Natural Earth is in the same projection as the campaign. Keep the
    historical shipping reaches and snap tributaries to their actual banks.
    Short headwaters are simplified in degrees, before projecting.
    """
    def course(name):
        return max(natural[name],key=len)

    def nearest(points,ll):
        return np.argmin(np.linalg.norm(points-forward(ll),axis=1))

    def branch(coords, target, ll):
        return np.vstack([forward(coords),target[nearest(target,ll)]])

    def to_port(points,ll):
        return np.vstack((points,forward(ll)))

    # Dadu follows the western valley to the Min below Chengdu. The
    # former brush crossed the Yellow River at its first bend.
    dadu=course('Dadu')
    minjiang=reaches['min:qianwei:nanguang']
    dadu=np.vstack((dadu,minjiang[nearest(minjiang,[104.19,29.59])]))
    # The registered Yulin berth is upstream of the Yu confluence.
    # Keep the tributary on the Guangxi side of the Red River divide.
    yu=np.vstack((course('You'),course('Yong'),course('Yu')[::-1]))
    # Natural Earth uses “Quan” for two unrelated stretches. Use only
    # the Qian below the confluence with the Liu in Guangxi.
    qian=min(natural['Quan'],key=lambda p:np.linalg.norm(p[-1]-course('Hongshui')[-1]))
    # The surveyed Yu meanders through Yulin's icon at this resolution.
    # End the bend at the registered quay on the north side of the seat.
    yu=np.vstack((yu[:nearest(yu,[109.38,22.75])], forward([[109.35,22.93],[109.43,23.1]]),
                  reaches['pearl:yulin:cangwu'][0]))
    hong=np.vstack((course('Hongshui'),qian[::-1]))
    fujian=min(natural['Min'],key=lambda p:np.linalg.norm(p[-1]-forward([119.09,26.15])))
    datong=[[99.28,38.14],[99.71,37.97],[100.1,37.75],[100.65,37.57],
            [101.08,37.37],[101.53,37.38],[101.89,37.15],[102.31,37.03],
            [102.68,36.7],[102.92,36.47]]
    return {
        'daxia':branch([[102.53,35.21],[102.77,35.23],[103.04,35.44],
                        [103.23,35.56],[103.17,35.68]],yellow,[103.08,35.83]),
        'chishui':branch([[104.9,27.67],[105.16,27.63],[105.42,27.81],
                          [105.72,27.84],[106.05,27.8],[106.17,28.16],
                          [106.03,28.36],[105.7,28.57],[105.74,28.7]],yangtze,[105.84,28.81]),
        'dadu':dadu,
        'qingyi_shu':branch([[102.65,30.74],[102.82,30.4],[102.98,30.27],
                            [103.1,30.05],[103.31,29.95],[103.49,29.77]],dadu,[103.72,29.56]),
        'min_head':forward([[103.72,32.77],[103.6,32.39],[103.75,32.03],[103.68,31.8],
                            [103.43,31.47],[103.57,31.24],[103.62,30.98],[104.08,30.63]]),
        'nanpan':course('Nanpan'),
        'beipan':to_port(forward([[104.06,26.65],[104.48,26.21],[104.78,26.15],
                         [105.05,26.24],[105.53,26.09],[105.65,25.72],[106.12,25.62],
                         [106.49,25.41]]),[106.97,25.23]),
        'hongshui':np.vstack((hong,reaches['pearl:yulin:cangwu'][nearest(reaches['pearl:yulin:cangwu'],[110.15,23.45])])),
        'liu':np.vstack((course('Duliu'),course('Rong'),course('Liu'))),
        'yu':np.vstack((yu,reaches['pearl:yulin:cangwu'][nearest(reaches['pearl:yulin:cangwu'],[110.15,23.45])])),
        'lo':branch([[105.21,22.48],[105.14,22.27],[105.23,22.1],[105.2,21.8],
                     [105.34,21.55]],course('Hong'),[105.44,21.3]),
        'datong':forward(datong),
        'zuli':branch([[105.03,35.44],[105.01,35.67],[104.72,35.91],[104.65,36.16]],yellow,[104.35,36.39]),
        'tao':branch([[101.89,34.42],[102.22,34.57],[102.54,34.59],[102.82,34.72],
                      [103.35,34.56],[103.69,34.68],[103.83,34.96],[103.72,35.31],
                      [103.51,35.61]],yellow,[103.39,35.87]),
        'maqu_bai':branch([[103.4,33.11],[103.18,33.06],[102.98,32.94],[102.72,33.04],
                           [102.57,33.25]],yellow,[102.48,33.54]),
        'maqu_hei':branch([[103.19,33.19],[103.05,33.49],[102.78,33.71],[102.57,33.84]],yellow,[102.31,33.77]),
        'qu':forward([[107.75,32.47],[107.57,32.06],[107.5,31.66],[107.3,31.28],
                      [106.69,30.91],[106.69,30.43],[106.85,30.1],[106.69,29.8],[106.28,29.82]]),
        'ba_qu':forward([[106.87,32.49],[106.69,32.31],[106.8,32.07],[106.72,31.83],
                         [106.83,31.52],[106.69,30.91]]),
        'yalu':forward([[127.88,41.85],[127.46,41.57],[127.2,41.47],[126.91,41.74],
                        [126.67,41.39],[126.06,40.92],[125.72,40.84],[125.25,40.53],
                        [124.39,40.1],[124.35,39.8]]),
        'min_fujian':to_port(fujian,[119.66,26.05]),
        'gong':forward([[116.41,25.78],[116.12,25.68],[115.85,25.71],[115.56,25.92],[115.07,25.99]]),
        'luan':course('Luan'),
    }


def hydrography(cache,fetch,reg,land,paths,channels,ink=None):
    """Keep the surveyed navigation terminals and share the same ink with the boat paths."""
    water = np.zeros_like(land)
    lakes = {}
    for name,poly in vectors(cache,'lakes',fetch):
        if name in ('Qinghai Hu','Tai Hu','Poyang Hu','Dongting Hu','Tonlé Sap','Siling Co','Yamzho Yumco'):
            mask = lakes.setdefault(name,np.zeros_like(land))
            polygon(mask,forward(poly),True)
            water |= mask
    atlas = config('atlas-28')
    for k,(_,pts) in atlas['lakes'].items():
        if k!='qinghai':
            polygon(water,reg.fit(pts),True)
    for k,indices in historic_lakes():
        if k not in ('yunmeng_east','yunmeng_west'):
            continue
        a = np.array(sorted(indices))
        pts = np.column_stack((a%(W//2),a//(W//2)))*2+1
        x,y = (reg.fit(pts)//2).astype(int).T
        water[y,x] = True

    if ink is not None:
        ink.keep = water.copy()

    # Share the exact registered polylines with the optional art pass.
    # The campaign still uses the original strokes, including every port.
    def channel(key, line, width):
        stroke(water,line,width)
        if ink is not None:
            ink.add(key,line,width)

    # New margins include the full headwaters and neighbouring drainages.
    # Present-day lower Huang and reclaimed delta channels are deliberately omitted.
    natural = defaultdict(list)
    for name,pts in vectors(cache,'rivers_lake_centerlines',fetch):
        line = forward(pts)
        natural[name].append(line)
        if name in {'Tongtian','Jinsha','Yalong','Nu','Salween','Ayeyarwady','Chindwin',
                    'Sittong','Ganges','Yarlung','Brahmaputra','Dihang','Za','Lancang',
                    'Mekong','Namhan','Nakdong','Cagayan','Chao Phraya','Ping','Yom',
                    'Ussuri','N\'Mai','Mytinge','Irrawaddy Delta','Tumen','Mun','Chi','Hong'}:
            # Leave a dry cell between parallel gorges of the N'Mai and Nu.
            channel(name,line,1.6 if name=="N'Mai" else 3.2)
    # Match adjoining sections by their upstream/downstream ends. Do not
    # carry the modern Yellow River east across the historical floodplain.
    def extend(main,pieces,at_start=False):
        result = main[::-1] if at_start else main
        remaining = [line for line in pieces if line is not main]
        while remaining:
            gap,i,rev = min((np.linalg.norm(result[-1]-line[end]),i,end==-1)
                            for i,line in enumerate(remaining) for end in (0,-1))
            if gap>1:
                break
            part = remaining.pop(i)
            result = np.vstack((result,part[::-1] if rev else part))
        return result[::-1] if at_start else result

    upper = extend(max(natural['Huang'],key=len),natural['Huang'],at_start=True)
    middle = extend(max(natural['Chang Jiang'],key=len),natural['Chang Jiang'])
    lower = extend(max(natural['Yangtze'],key=len),natural['Yangtze'],at_start=True)
    channel('Huang',upper,4)
    channel('Chang Jiang',middle,4.4)
    channel('Yangtze',lower,4.4)
    # Close the short gaps between separately catalogued reaches.
    def join(line,a,b):
        i,j = [int(np.argmin(np.linalg.norm(line-p,axis=1))) for p in (a,b)]
        section = line[i:j+1] if i<=j else line[j:i+1][::-1]
        return np.vstack((a,section,b))

    # Mainland Han only (Natural Earth also has a Korean Han). Retain the
    # pre-1194 independent Huai estuary, not today's Hongze reservoir.
    han = sorted((p for p in natural['Han'] if p[:,0].min()<forward([120,32])[0]),
                 key=lambda p:p[:,0].min())
    han = np.vstack([forward([[106.28,32.83]]),*(p if p[0,0]<p[-1,0] else p[::-1] for p in han)])
    huai = np.vstack([forward([[113.34,32.4],[113.54,32.38]]),
                      *sorted(natural['Huai'],key=lambda p:p[0,0]),
                      forward([[116.57,32.55],[116.68,32.55],[116.78,32.6],
                               [116.9,32.7],[116.86,32.77],[117.02,32.78],[117.1,32.87],
                               [117.18,32.94],[117.32,32.91],[117.4,32.95],[117.52,32.94],
                               [117.65,32.88],[117.76,32.96],[117.86,33.13],[118.04,33.13],
                               [118.19,33.05],[118.31,33.08],[118.5,33.02],[118.65,33.16],
                               [118.71,33.27],[118.92,33.43],[118.99,33.52],[119.09,33.62],
                               [119.23,33.71],[119.31,33.85]]),reg.fixed[1069,359]])
    courses = {'han':han,'huai':huai}
    network = config('river-network')
    names = {endpoints(r['points']):r['id'] for r in network['reaches']}
    rivers = {}
    for raw,points in paths['rivers'].items():
        xy = reg.line(points)
        reach = names.get(raw,'')
        if reach.split(':')[0] in courses:
            xy = join(courses[reach.split(':')[0]],xy[0],xy[-1])
        elif raw in {'996 379:1101 359','894 392:945 381','996 379:1031 375','856 417:894 392'}:
            xy = join(huai,xy[0],xy[-1])
        if reach=='yellow:jincheng:shuofang':
            xy = join(upper,xy[0],xy[-1])
        if reach.startswith('yangtze:') and reach.split(':')[1] in {
                'jiangyang','bajun','fuling','badong','jianping','yiling','yidu','nanjun'}:
            xy = join(middle,xy[0],xy[-1])
        if reach.startswith('yangtze:') and reach.split(':')[1] in {
                'dongting','jiangxia','hankou','wuchang','qichun','chaisang','pengli','lujiang','danyang'}:
            xy = join(lower,xy[0],xy[-1])
        rivers[endpoints(points)] = simplify(xy,.33)
    # Non-navigable reaches still supply a continuous channel to the chart.
    for k,pts in channels['unserved'].items():
        if k in {'han:upper','huai:upper','huai:old-mouth'}:
            line = courses[k.split(':')[0]]
        elif k=='yellow:great-bend':
            line = join(upper,reg.ports[tuple(pts[0])],reg.ports[(641,326)])
        else:
            line = reg.line(channels['display'].get(k,pts))
        channel(k,line,4)
    for tag,line in rivers.items():
        channel(names.get(tag,tag),line,4)

    extras = {**atlas['rivers'],**config('southern-29')['rivers'],**channels['tributaries']}
    replaced = {'yellow_head','jinsha','jinsha_lower','yalong','yalong_head','mekong',
                'mekong_upper','red','mun','chi','cagayan','nakdong','han_east'}
    targets = {'yellow_head':upper,'yellow':upper,'yangtze':np.vstack([middle,lower]),
               'jinsha_lower':max(natural['Jinsha'],key=len),'yalong':max(natural['Yalong'],key=len),
               'red':max(natural['Hong'],key=len),'mekong':np.vstack(natural['Mekong']),
               'mun':np.vstack(natural['Mun'])}
    for k,name in [('dongting','Dongting Hu'),('pengli','Poyang Hu'),('taihu','Tai Hu'),('qinghai','Qinghai Hu')]:
        targets[k] = np.argwhere(lakes[name])[:,::-1]*2+1
    marine = cKDTree(np.argwhere(~land)[:,::-1]*2+1)
    surveyed=surveyed_branches(natural,{names[key]:v for key,v in rivers.items() if key in names},upper,middle)
    for k,(_,outlet,width,knots) in extras.items():
        if k in replaced:
            continue
        if k in surveyed:
            line=surveyed[k]
            if outlet=='sea':
                line=np.vstack((line,marine.data[marine.query(line[-1])[1]]))
            if np.max(np.linalg.norm(np.diff(line,axis=0),axis=1))>32:
                raise ValueError('Disconnected survey for '+k)
            channel(k,line,min(width,3.4))
            continue
        line = reg.line(channels['display'].get(k,knots))
        if k=='pampanga':
            line = forward([[121.11,16.15],[121.08,15.75],[120.9,15.4],[120.78,15.1],[120.66,14.8]])
        if outlet in courses:
            target = courses[outlet]
            line[-1] = target[np.argmin(np.linalg.norm(target-line[-1],axis=1))]
        if k == 'du':
            # The old stroke starts inside the Yangtze at Badong after
            # registration. Both Du headwaters drain north of the divide.
            # Keep the surveyed lower course, including the Han junction.
            fork = forward([110.02, 32.01])
            west = forward([[109.41,31.78],[109.5,31.92],[109.66,31.88],
                            [109.75,31.98],[109.88,32.04]])
            south = forward([[110.03,31.60],[110.12,31.72],[110.08,31.84],
                             [110.13,31.93]])
            for source in (west,south):
                channel('du:head',np.vstack((source,fork)),2.1)
            line = np.vstack((fork, [644,398], line[-1]))
        if outlet=='sea':
            line = np.vstack((line,marine.data[marine.query(line[-1])[1]]))
        elif outlet in targets:
            points = targets[outlet]
            q = points[np.argmin(np.linalg.norm(points-line[-1],axis=1))]
            if np.linalg.norm(q-line[-1])<35:
                line = np.vstack((line,q))
        channel(k,line,min(width,3.8))
    return water & land,rivers


def register(cache,fetch):
    """Shared control points for campaign geography and offline painting."""
    args = ['node','game/build_map_bridges.cjs','--atlas-paths']
    env = os.environ.copy()
    env.setdefault('NODE_PATH',str(GAME.parent/'tools/browser-tests/node_modules'))
    paths = json.loads(subprocess.check_output(args,cwd=GAME.parent,env=env))
    campaign = json.loads((GAME/'data/campaigns/208-10.json').read_bytes())
    config_geo = config('geographic-216')
    land = shore(cache,fetch)
    for ring in config_geo['shoreCuts'].values():
        polygon(land,forward(ring),False)
    channel = config('river-bends-29')
    reg = Registration(config_geo,paths,campaign,config('river-network'),channel['ports'])
    # The stable lookup key is the endpoints of a *registered* legacy stroke.
    strokes = {}
    for d,kind in [*paths['modes'].items(),*((part,'land') for full in paths['roads']
                    for part in re.split('(?=M)',full) if part)]:
        p = parse(d)
        tag = endpoints(p)
        previous = strokes.get(tag)
        if previous is not None and previous[0]!=kind:
            raise ValueError('Ambiguous route key '+tag)
        strokes[tag] = (kind,p)
    sea = sea_mask(land)
    ports = sea_nodes(config_geo,config('maritime-211'),
                      [p for mode,p in strokes.values() if mode=='sea'],sea,land)
    # A berth is on the navigable river, not at an inland county seat.
    # Legacy reach identifiers stay valid in saved orders.
    for berth,geo in {(605,455):(110.82,32.83),(816,432):(114.98,32.39),
                    (856,417):(115.44,32.42),(894,392):(116.26,32.57),
                    (904,386):(116.5,32.49),(996,379):(118.5,33.02),
                    (1031,375):(118.99,33.52)}.items():
        reg.ports[berth] = forward(geo)
    reg.fixed.update(reg.ports)
    reg.fixed.update(ports)
    # Some historic pier identifiers refer to a corner of the sea cell.
    for old in [(1146,101),(992,154),(995,186),(1104,620),(1145,483)]:
        new = min(ports,key=lambda p:hypot2(p,old))
        if hypot2(new,old)<10:
            reg.fixed[old] = ports[new]
    return reg,land,paths,channel,strokes,sea,ports


def build(cache,fetch):
    reg,land,paths,channel,strokes,sea,ports = register(cache,fetch)
    config_geo = config('geographic-216')
    heights = elevations(cache,fetch)
    heights[~land.repeat(2,axis=0).repeat(2,axis=1)] = 0
    water,rivers = hydrography(cache,fetch,reg,land,paths,channel)
    # Preserve established seats beside the corrected Yangtze, Min and Yu.
    seats={'badong':[629,431],'wenshan':[459,411],'shujun':[471,443],'yulin':[625,701]}
    cities = nearby(land & ~water,{**reg.cities,**{k:np.array(p,dtype=float) for k,p in seats.items()}})
    for cid,p in paths['cities']:
        reg.fixed[tuple(p)] = cities[cid]
    # Keep all road junctions consistently inland and all piers on the same shore.
    junctions = sorted({tuple(pt) for mode,p in strokes.values() for pt in (p[0],p[-1])
                        if tuple(pt) not in reg.fixed})
    natural = dict(zip(junctions,reg.fit(junctions)))
    reg.fixed.update(nearby(land,natural))

    heights2 = heights[1::2,1::2].astype(float)
    relief = maximum_filter(heights2,5)-minimum_filter(heights2,5)
    cost = np.where(land,1+(relief>500).astype(int),0).astype(np.uint8)
    terrain = np.minimum(2,relief/730)+water*5.5
    depth = distance_transform_edt(sea)
    sailing = np.clip((depth-3)*.14,0,3.5)+np.clip(2-depth,0,1)*.45
    result = {}
    labels = np.zeros_like(land)
    for tag,(mode,p) in strokes.items():
        rev = endpoints(p[::-1])
        if rev in result:
            continue
        if mode=='sea':
            a,b = ports[tuple(p[0])],ports[tuple(p[-1])]
            line = route(a,b,sea,sailing)
            # Round coastal bends, retaining exact piers. Never cut across a
            # headland, even where the original route hugs a single wet cell.
            for _ in range(2):
                u,v = line[:-1],line[1:]
                arcs = np.stack((.78*u+.22*v,.22*u+.78*v),axis=1)
                smooth = np.vstack((a,arcs.reshape(-1,2),b)).round(3)
                if not sea[cells(smooth)].all():
                    break
                line = smooth
        elif mode=='river':
            line = rivers.get(tag)
            if line is None and rev in rivers:
                line = rivers[rev][::-1]
            if line is None:
                line = reg.line(p)
            line = simplify(line,.32)
            stroke(water,line,3.8)
        else:
            line = simplify(reg.line(p),.36)
            # These established approaches must retain their original
            # bends even after their local river crossing changes.
            if tag in config_geo['bankRoads']:
                line = np.array([line[0],*config_geo['bankRoads'][tag],line[-1]])
            else:
                line = approaches(p,line,land,ports,terrain,water)
            # The Badong–Fuling approach crosses the Yangtze beside the
            # seat. Keep that crossing when the north bank becomes dry.
            if tag == '555 476:474 530':
                line = np.vstack((line[0], [623,439], [607,439], [595,453], line[-1]))
            stroke(labels,line,2.4)
        result[tag] = np.round(line,3).tolist()
    water &= land
    cost[water] = 3
    if any(water[int(y/2),int(x/2)] for x,y in cities.values()):
        raise ValueError('New channel under a city')
    dividers = np.zeros_like(land)
    for line in paths['divides']:
        stroke(dividers,reg.fit(line),1)
    # Separate territory from decorative terrain beyond the campaign marches.
    # Limit only the unpopulated exterior. Interior gaps stay connected.
    boundary = np.zeros_like(land)
    polygon(boundary,forward(config_geo['frontier']),True)
    territory = cost.copy()
    territory[~boundary] = 0
    label_cost = (labels*10+water*5).reshape(H//4,2,W//4,2).max(axis=(1,3))
    # Linear interpolation table for legacy free points, e.g. infrastructure.
    yy,xx = np.mgrid[0:H+1:16,0:W+16:16]
    samples = reg.fit(np.column_stack([xx.ravel(),yy.ravel()])).reshape(*xx.shape,2)
    art = dict(ridges={k:[name,forward(pts).round(3).tolist()] for k,(name,pts)
                       in config_geo['watersheds'].items()},
               dry_basin=['柴達木',forward(config_geo['basin']).round(3).tolist()])
    data = dict(projection=PROJECTION,art=art,cities={k:p.round(3).tolist() for k,p in cities.items()},
                land=encode(cost,6),districts=encode(territory,6),water=spans(set(np.flatnonzero(water).tolist())),
                divides=spans(set(np.flatnonzero(dividers & land & ~water).tolist())),
                paths=result,labels=encode(label_cost,4),table=np.round(samples,1).tolist(),
                anchors={key(k):np.round(p,3).tolist() for k,p in reg.fixed.items()})
    return data,zlib.compress(heights.tobytes(),9)


def hypot2(p,q):
    return sum((a-b)**2 for a,b in zip(p,q))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('cache',type=Path)
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    data,grid = build(args.cache,args.fetch)
    script = 'globalThis.GameMapGeography='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';\n'
    for path,content in [(GAME/'map-geography.js',script.encode()),(SOURCE/'geographic-metres.zlib',grid)]:
        if args.check:
            if path.read_bytes()!=content:
                raise ValueError('Stale '+path.name)
        else:
            path.write_bytes(content)
        print(path.name,len(content),hashlib.sha256(content).hexdigest())
