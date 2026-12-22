"""Build the Map 2.16 geographic presentation from surveys and saved-route keys."""
import argparse
from base64 import b64encode
from collections import defaultdict
import hashlib
import json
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


def hydrography(cache,fetch,reg,land,paths,channels):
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
            stroke(water,line,3.2)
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
    stroke(water,upper,4)
    stroke(water,middle,4.4)
    stroke(water,lower,4.4)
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
        stroke(water,line,4)
    for line in rivers.values():
        stroke(water,line,4)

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
    for k,(_,outlet,width,knots) in extras.items():
        if k in replaced:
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
                stroke(water,np.vstack((source,fork)),2.1)
            line = np.vstack((fork, [644,398], line[-1]))
        if outlet=='sea':
            line = np.vstack((line,marine.data[marine.query(line[-1])[1]]))
        elif outlet in targets:
            points = targets[outlet]
            q = points[np.argmin(np.linalg.norm(points-line[-1],axis=1))]
            if np.linalg.norm(q-line[-1])<35:
                line = np.vstack((line,q))
        stroke(water,line,min(width,3.8))
    return water & land,rivers


def build(cache,fetch):
    args = ['node','game/build_map_bridges.cjs','--atlas-paths']
    paths = json.loads(subprocess.check_output(args,cwd=GAME.parent))
    campaign = json.loads((GAME/'data/campaigns/208-10.json').read_bytes())
    config_geo = config('geographic-216')
    land = shore(cache,fetch)
    for ring in config_geo['shoreCuts'].values():
        polygon(land,forward(ring),False)
    heights = elevations(cache,fetch)
    heights[~land.repeat(2,axis=0).repeat(2,axis=1)] = 0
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
    water,rivers = hydrography(cache,fetch,reg,land,paths,channel)
    # Retain Badong's established north-bank seat. Removing the false
    # channel exposes the old port approach, not a new city location.
    cities = nearby(land & ~water,{**reg.cities,'badong':np.array([629.,431.])})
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
