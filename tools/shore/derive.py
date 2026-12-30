"""Rebuild the dated coastal interfaces, without modifying the sealed base atlas."""
from collections import defaultdict
import math
import numpy as np
import shapely as sh
from shapely.ops import substring
from skimage.graph import route_through_array
from rivers import align
from terrain import OUT, compact, dem, land, read, water

atlas, gis, coast = map(read, ('survey', 'gis-data', 'coasts'))
base = len(atlas['arcs'])
arcs = [None]+[np.array(row).reshape(-1, 2)/32 for row in atlas['arcs']]
original = arcs.copy()
changed, replacements, additions, matched = {}, {}, defaultdict(list), []
lanes = gis['paths']
ledger = []


def line(*parts):
    pts = np.rint(np.vstack(parts)*32)/32
    return pts[np.r_[True, (np.diff(pts, axis=0) != 0).any(1)]]


def replace(i, *parts):
    pts = line(*parts)
    assert len(pts) >= 2 and sh.LineString(pts).is_simple, i
    changed[i] = (pts*32).astype(int).flatten().tolist()
    if i == len(arcs):
        arcs.append(pts)
    else:
        arcs[i] = pts
    return i


def new(*parts):
    return replace(len(arcs), *parts)


def ring(refs, table=arcs):
    seq = [table[abs(a)][::1 if a > 0 else -1] for a in refs]
    for l, r in zip(seq, seq[1:]+seq[:1]):
        assert np.array_equal(l[-1], r[0]), (refs, l[-1], r[0])
    return sh.Polygon(line(*seq))


def coast_path(p, a, b):
    edge = sh.LineString(p.exterior)
    start, end = (edge.project(sh.Point(q)) for q in (a,b))
    if start > end:
        return coast_path(p, b, a)[::-1]
    direct = substring(edge, start, end)
    if direct.length > edge.length/2:
        direct = sh.LineString(line(substring(edge, start, 0).coords, substring(edge, edge.length, end).coords))
    return np.array(direct.simplify(.145).coords)


def island(p):
    # Smooth only the 1/8-cell raster steps. Never connect separate components.
    geom = p.simplify(.12)
    pts = np.array(geom.exterior.coords)
    cuts = np.stack([.8*pts[:-1]+.2*pts[1:], .2*pts[:-1]+.8*pts[1:]], axis=1).reshape(-1,2)
    path = line(cuts, cuts[0])
    return new(path if sh.Polygon(path).is_valid and sh.Polygon(path).area > .85*p.area else pts)


# A hole closed by two districts becomes one edge used in opposite order.
for left, right in [(89,187), (748,756), (1047,1062)]:
    replacements[right] = [left]
    replace(left, arcs[left][[0,-1]])
# The unserved lower Yalu has no sailing track. Bisect successive wet cross sections.
middle = []
for y in np.arange(296.5,303.8,.375):
    row = water(1358,296,10,8)[int((y-296)*8)]
    xs = np.flatnonzero(row)
    middle.append([1358+(xs.min()+xs.max()+1)/16, y])
replace(71, arcs[71][:-2], middle[:4])
replace(72, middle[3:11])
replace(73, middle[10:], arcs[73][-1])
replacements[106] = [72]
for p in land(1345,288,70,41)[3:5]:
    additions['guonei'].append([island(p)])

# Three Han polities. Use the mountain divide west of the Nakdong basin.
# This is an inferred administrative catchment, not a recorded Mahan frontier.
korea = land(1390,393,105,89)
main = korea[0]
ridge = dem[20:134,80:].astype(float)  # 1440..1476, 400..457
cost = 1+4*np.exp(-np.maximum(0,ridge)/380)
track,_ = route_through_array(cost, (62,52), (100,30))
ridge = sh.LineString([(1440+j/2,400+i/2) for i,j in track]).simplify(.6)
west = coast_path(main, [1416,400], [1455,451])
east = coast_path(main, west[-1], [1488,443])
divide = new(np.array(ridge.coords)[:-1], west[-1])
replace(272, arcs[272][0], west)
replace(257, east, arcs[257][-1])
replacements[272] = [272, -divide, -250]
replacements[257] = [divide,257]
for p in korea[2:]:
    x,y = p.centroid.coords[0]
    if x < 1485:
        additions['mokji' if x<1455 else 'gaya'].append([island(p)])

# Follow the navigated main stream, excluding the returning berth spur.
wu, yue, north, *isles = land(1240,510,80,112)
upstream = lanes['1050,401:1089,406'][1]
trunk = upstream[-3:-1]+lanes['1089,406:1145,427'][1][1:-1]
for i in (390,947):
    replace(i, arcs[i][:-1], trunk[0])
for i in (963,1076):
    replace(i, trunk[0],arcs[i][2:])
replace(428, upstream[5:1:-1], lanes['968,502:1050,401'][1][-4:-13:-1], arcs[428][-1])
tail = lanes['1145,427:1155,425'][1][2:]
key = '1155,425:1183,415'
_, end, *gate = atlas['mouths'][key]
mouth = line(trunk[-1], tail, lanes[key][1][1:end],gate)
replace(391, trunk[::-1])
replace(948, trunk)
replace(400, mouth)
replace(402, arcs[402][:44], coast_path(north, arcs[402][43], [1283.3,544.3]), gate)
replace(471, trunk[-1], [1264.062,544.312],[1263.56,544.875],arcs[471][-1])
# The same river reaches border different districts at different dates.
for i in [392,393,394,395,396,397,398,399,401,472,473,474,475,476,477,949,962]:
    replacements[i] = []


# Qiantang confluence and the Fuchun branch. The three-way node is the
# junction in the water graph, not the pier on either side.
fork = lanes['1115,501:1135,461'][1][1:]
estuary = line(lanes['1115,501:1131,503'][1][1:], lanes['1131,503:1147,483'][1][1:],
               atlas['mouths']['sea425:1147,483:bay'][2:])
for i in (451,758,960,1077):
    head = arcs[i]
    head = head[:np.flatnonzero(head[:,1]<581.6)[-1]+1] if i!=1077 else head[:1]
    replace(i, head, fork[15::-1] if i!=1077 else fork[14::-1])
for i in (452,518,764,768,1078):
    replacements[i] = []
for i in (453,1079):
    replace(i,estuary)
for i in (763,1038,1084):
    replace(i,fork[0],arcs[i][5:])
# Rebuild both shores up to each mouth. Leave the coast south of the
# common anchor untouched, including later Linhai / Jian'an partitions.
for i in (517,1041,1088):
    j = np.where(arcs[i][:,1] == 616.5)[0][0]
    replace(i,estuary[-1],coast_path(yue, [1274.9,596.2],arcs[i][j]), arcs[i][j:])
east_wu = coast_path(wu,[1274.8,553],[1274.9,587.8])
for i in (454,961,1080):
    replace(i,gate,east_wu,estuary[-1])
    if i!=961:
        replacements[i] = [-471,400,i]
    else:
        replacements[i] = [400,i]
for p in isles:
    if p.centroid.y > 570 and p.area >= .05:
        additions['kuaiji' if p.centroid.y>585 else 'wujun'].append([island(p)])

# Record the sailing references independently of the atlas identifiers.
for i,seq in [(391,trunk[::-1]),(948,trunk),(400,mouth),(453,estuary),(1079,estuary)]:
    matched.append((i,seq))

# Superseded detached traces inside the resurveyed windows. Elsewhere
# match each small offshore outline with a separate dry component.
quiet = set(coast['quiet'])
removed = {176,255,269,273,284,296,258,259,403,405,406,950,388,478,480,450,519,521,523,1081}
decisions = {}


def satellite(refs):
    code = abs(refs[0])
    if code in removed:
        return []
    if not set(map(abs,refs)).issubset(quiet):
        return [refs]
    if code not in decisions:
        prior = ring(refs,original)
        x,y = (math.floor(n)-8 for n in prior.centroid.coords[0])
        candidates = [p for p in land(x,y,17,17) if sh.box(x,y,x+17,y+17).contains_properly(p)
                      and p.intersection(prior).area > .05 and p.area >= .25]
        decisions[code] = [[island(p)] for p in candidates]
        # Preserve a real mainland fragment in other regions if the window
        # cannot resolve the full coast (for example northern Kyushu).
        if not candidates and not prior.exterior.is_ccw:
            dry = sum(p.intersection(prior).area for p in land(x,y,17,17))
            if dry>=.25*prior.area and dry>.4:
                decisions[code] = [refs]
                ledger.append((code,round(prior.area,4),0,'retain-mainland'))
                return decisions[code]
        ledger.append((code,round(prior.area,4),len(candidates),'isolated' if candidates else 'no-isolated-match'))
    return decisions[code]


def revised(refs):
    out = []
    for a in refs:
        row = replacements.get(abs(a),[abs(a)])
        out.extend(row if a>0 else [-v for v in row[::-1]])
    return out


def layer(rings, table):
    ps = [ring(r,table) for r in rings]
    return sh.symmetric_difference_all(ps) if len(ps)>1 else ps[0]


def measure(old, current, runs):
    # Keep the previous inland cells and area convention. Only update
    # the symmetric difference, and never count water as new cropland.
    diff = old.symmetric_difference(current)
    delta = 0.0
    cells = {n for start,end in runs for n in range(start,end)}
    xmin,ymin,xmax,ymax = diff.bounds
    if not diff.is_empty:
        ox,oy = math.floor(xmin),math.floor(ymin)
        grid = water(ox,oy,math.ceil(xmax)-ox,math.ceil(ymax)-oy)
    for part in sh.get_parts(diff):
        if part.area == 0:
            continue
        x,y,r,b = part.bounds
        x,y,r,b = math.floor(x),math.floor(y),math.ceil(r),math.ceil(b)
        dry = grid[(y-oy)*8:(b-oy)*8,(x-ox)*8:(r-ox)*8]==0
        yy,xx = np.nonzero(dry)
        xx,yy = x+(xx+.5)/8,y+(yy+.5)/8
        keep = sh.contains_xy(part,xx,yy)
        gain = sh.contains_xy(current,xx[keep],yy[keep])
        delta += np.sum(np.where(gain,1,-1)*np.cos(np.radians(50-yy[keep]/30)))*111.195**2/(26*30*64)
        for j in range((y+300)//2,(b+300)//2+1):
            for k in range((x+312)//2,(r+312)//2+1):
                point = sh.Point(2*k-311,2*j-299)
                if part.covers(point):
                    (cells.add if current.contains(point) else cells.discard)(j*1092+k)
    packed = []
    for index in sorted(cells):
        if packed and packed[-1][1]==index:
            packed[-1][1] += 1
        else:
            packed.append([index,index+1])
    return round(delta),packed


registered = align(atlas, lanes, arcs, changed, replacements, replace, line)
edits, polygons, rows = {}, {}, []
for epoch,sites in atlas['dates'].items():
    for city, idx in sites.items():
        if idx in polygons:
            continue
        rings,area,runs = atlas['shapes'][idx]
        main_ring = max(rings,key=lambda r:ring(r,original).area)
        edited = [revised(main_ring)]
        for r in rings:
            if r is not main_ring:
                edited.extend(satellite(r))
        edited.extend(additions[city])
        if edited==rings and not any(abs(a) in changed for r in rings for a in r):
            polygons[idx] = layer(rings,original)
            continue
        before = layer(rings,original)
        for r in edited:
            assert ring(r).is_valid, (city,idx,r,sh.is_valid_reason(ring(r)))
        after = layer(edited,arcs)
        total = sum(ring(r).area for r in edited)
        assert after.is_valid and abs(total-after.area)<1e-6, (city,idx,total,after.area)
        d, cells = measure(before,after,runs)
        edits[idx] = [edited,area+d,cells]
        polygons[idx] = after
        rows.append((city,idx,len(rings),len(edited),area,area+d))


def tsv(name, cols, data):
    (OUT/name).write_text(cols+'\n'+''.join('\t'.join(map(str,row))+'\n' for row in data))


def verify():
    audit = []
    probes = {'mokji': [(1448,440), (1407,449), (1406,455), (1411,466), (1418.0625,470.3125)],
              'gaya': [(1460,440), (1474.4375,446.4375)], 'wujun': [(1260.5,590.6), (1312,578.5), (1263.8125,544.9375)],
              'kuaiji': [(1302,598), (1305,592), (1308,592), (1306.8,604.6)]}
    checked = set()
    records = []
    for epoch,sites in atlas['dates'].items():
        for city,points in probes.items():
            i = sites[city]
            if i in checked:
                continue
            checked.add(i)
            prior = layer(atlas['shapes'][i][0],original)
            for xy in points:
                p = sh.Point(xy)
                assert polygons[i].covers(p), (epoch,city,xy)
                records.append((city,i,*xy,int(prior.covers(p)),1))
    tsv('anchors.tsv','city\tshape\tx\ty\tbefore\tafter',records)
    for epoch, sites in atlas['dates'].items():
        owners = defaultdict(list)
        seat_count = 0
        pairs = list(sites.items())
        geom = [polygons[i] for _,i in pairs]
        tree = sh.STRtree(geom)
        for n,(city, i) in enumerate(pairs):
            for r in edits.get(i, atlas['shapes'][i])[0]:
                for a in r:
                    owners[abs(a)].append(a)
            if i not in edits:
                continue
            point = sh.Point(gis['dates'][epoch]['sites'][city][0])
            assert geom[n].covers(point), (city,epoch,point)
            seat_count += 1
            for j in tree.query(geom[n],predicate='intersects'):
                if n!=j:
                    overlap = geom[n].intersection(geom[j]).area
                    assert overlap<1e-7, (epoch, city, pairs[j], overlap)
        assert all(len(v)==1 or (len(v)==2 and sum(v)==0) for v in owners.values())
        assert not quiet.intersection(owners).difference(changed, {abs(a) for v in decisions.values() for ring_refs in v for a in ring_refs})
        audit.append((epoch,seat_count,len(owners),sum(len(v)==2 for v in owners.values())))
    tsv('rivers.tsv','arc\tchannel\tfrom\tto\tfirst\tlast\tresult',registered)
    tsv('epochs.tsv','date\tchanged_seats\tinterfaces\tshared',audit)
    tsv('changes.tsv','site\tshape\told_parts\tnew_parts\told_km2\tnew_km2',rows)
    tsv('traces.tsv','first_arc\tprior_size\tmatches\treason',ledger)
    tsv('channels.tsv','arc\tpoints\tmax_error',[
        (i,len(pts),max(sh.LineString(arcs[i]).distance(sh.Point(p)) for p in pts)) for i,pts in matched])
    edition = dict(base=base,arcs=changed,shapes=edits)
    (OUT/'interfaces.json').write_text(compact(edition)+'\n')
    print(len(audit),'epochs,',len(edits),'revised shapes,',len(changed),'interfaces')


verify()
