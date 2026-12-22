"""One display curve per river bed, shared by both projections and shipping."""
import hashlib
import json
import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.spatial import cKDTree

from geographic_grid import GAME, forward, inverse
from geographic_routes import endpoints, simplify


# End-to-end shipping records that duplicate a named survey. Retain the pier
# pairs as keys. Reuse the exact interval of the painted line in either direction.
RETRACE = {
    '812 277:836 249': 'baigou', '822 328:966 340': 'bian',
    '933 141:956 135': 'daqing', '898 136:933 141': 'daqing',
    '980 412:945 381': 'fei', '831 198:879 168': 'fuyang',
    '956 135:992 154': 'hai', '1064 397:1031 375': 'hangou',
    '1205 23:1175 82': 'liao', '1175 82:1146 101': 'liao',
    '936 84:943 109': 'lu', '936 84:956 135': 'lu',
    '855 166:898 136': 'pinglu', '978 73:943 109': 'quanzhou',
    '1058 532:1115 501': 'qian', '1115 501:1131 503': 'qian',
    '1131 503:1145 483': 'qian', '1135 461:1115 501': 'taihu_east',
    '828 400:856 417': 'ru', '1006 354:1031 375': 'si',
    '945 286:966 340': 'si', '966 340:1006 354': 'si',
    '835 341:875 347': 'sui', '875 347:1006 354': 'sui',
    '1198 83:1175 82': 'taizi', '822 343:892 366': 'wo_upper',
    '964 199:995 186': 'yellow:wei-jin-mouth', '1001 287:1006 354': 'yi_shu',
    '767 359:881 398': 'ying', '881 398:894 392': 'ying',
    '863 224:941 165': 'zhang', '941 165:956 135': 'zhang',
    '836 249:863 224': 'zhang', '879 168:956 135': 'ziya',
}
CANALS = {'pinglu', 'quanzhou', 'hangou', 'baigou'}
# The original coastal survey refers to a corner of the same sea cell.
CORNERS = {'1147 483': '1145 483', '1147 101': '1146 101', '993 155': '992 154',
           '995 187': '995 186', '1105 621': '1104 620'}
# Preserve the dense original surveys. The last segment of the Yu is a
# second tracing of the navigable Yulin–Cangwu reach.
DENSE = {'Tongtian','Jinsha','Chang Jiang','Yangtze','Yalong','dadu','han:upper','huai:upper'}


def read_chart(name):
    return json.loads((GAME/name).read_text().split('=', 1)[1].strip(' ;\n'))


def world(p):
    lon, lat = inverse(*np.asarray(p).T)
    return np.column_stack(((lon-72)*26, (50-lat)*30))


def station(p):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]


def section(line, a, b):
    i, j = [np.linalg.norm(line-k, axis=1).argmin() for k in (a,b)]
    if i == j:
        raise ValueError(f'Pier interval collapsed {a} {b}')
    return line[i:j+1] if i < j else line[j:i+1][::-1]


def confluences(xy):
    # From Bohai and Hejian, meet above the Zhangwu wharf. Both mouths
    # sit on the same trunk. The shared suffix is attached *after* fitting.
    ziya, daqing, zhang = xy['ziya'], xy['daqing'], xy['zhang']
    pier = daqing[-3]
    first, second = [1161.85, 347.36], [1160.63, 342.75]
    xy['ziya'] = np.vstack((ziya[:3], [1159.95, 353.45], first, second, pier,
                            [1166.72, 335.34], [1168.10, 331.42], ziya[-1]))
    xy['zhang'] = np.vstack((zhang[:-2], first))
    xy['daqing'] = np.vstack((daqing[:-3], second))
    # The Chaobai followed Lu for several bends below the junction.
    xy['chaobai'] = np.vstack((xy['chaobai'][:-2], xy['lu'][4]))
    # Correct folded tails and second beds at shared inlets. No changes
    # to river mouths, canal access, or independently surveyed deltas.
    xy['lei'] = xy['lei'][:-1].copy()
    xy['xiang:xiangdong:hengyang'] = np.insert(xy['xiang:xiangdong:hengyang'], 2, xy['lei'][-1], axis=0)
    xy['zi'] = np.vstack((xy['zi'][:-2], xy['xiang:changsha:yuan'][-1]))
    xy['bailong'] = np.vstack((xy['bailong'][:4], [857.54, 497.61], [862.17, 501.26],
                               xy['jialing_head'][-2]))
    # The last Xiao and Xiang chords left a needle of land at the two
    # Lingling crossings. Keep the common bed on the approach to both.
    fork = [1029.68, 720.52]
    xy['xiao'] = np.vstack((xy['xiao'][:-1], [1034.31, 734.48], [1032.18, 727.45], fork))
    xy['xiang_head'] = np.insert(xy['xiang_head'], -1, fork, axis=0)
    # Bring the Hutuo around the north bank at Changshan. A narrow
    # channel here must remain legible on the small regional chart too.
    xy['hutuo'][7] = [1102.14, 353.90]
    # Shape the long valley turns above Fuling and south of Dongting.
    xy['wu'] = np.vstack((xy['wu'][:7], [919.20, 657.76], [918.85, 652.87],
                          [921.10, 646.67], [919.59, 641.85], [915.52, 636.83],
                          xy['wu'][8], [919.5, 627.96], [919.03, 623.44], xy['wu'][9:]))
    xy['xiang:changsha:yuan'] = np.insert(xy['xiang:changsha:yuan'], 2, [1064.18, 639.08], axis=0)
    xy['xiang:xiangdong:hengyang'] = np.insert(xy['xiang:xiangdong:hengyang'], 2, [1057.96, 685.31], axis=0)
    xy['xiang:lingling:xiangdong'] = np.vstack((xy['xiang:lingling:xiangdong'][0],
            [1032.69,711.57], [1034.92,706.08], [1040.06,704.51], [1045.71,701.58],
            [1050.20,697.02], xy['xiang:lingling:xiangdong'][-1]))
    xy['gong'][-1] = xy['gan_head'][2]
    xy['sui'] = np.vstack((xy['sui'][:-2], xy['si'][9]))
    xy['yu'] = xy['yu'][:-1]
    # The old display and navigation surveys differ by up to six units.
    # Retain the upper survey and use the ports along a single lower course.
    xy['ying'] = np.vstack((xy['ying'][0], xy['767 359:881 398'], xy['881 398:894 392'][-1]))
    xy['qian'] = np.vstack((xy['qian'][:3], xy['1058 532:1115 501'],
                            xy['1115 501:1131 503'][1:], xy['1131 503:1145 483'][1:], xy['qian'][-1]))
    xy['liao'][7] = xy['taizi'][-1]
    xy['qian'] = np.insert(xy['qian'], 3, [1218.76, 613.77], axis=0)
    return {'zhang': first, 'daqing': second}


def bend(key, p, constraints):
    """Fit local tangents through the survey with irregular intermediate bends.

    Subdivide long chords by physical length. The same local terrain limits
    apply on both sides of a tile edge. No runtime or campaign randomness.
    """
    if key in CANALS or key=='yu':
        return p
    p = p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1)>.01]]
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], 'big'))
    knots = [p[0]]
    side = rng.choice([-1., 1.])
    for a,b in zip(p,p[1:]):
        length = np.linalg.norm(b-a)
        if length >= 7.0:
            tangent = (b-a)/length
            normal = np.array([-tangent[1], tangent[0]])
            count = max(1, round(length/rng.uniform(7.6, 10.6)))
            for j in range(count):
                t = (j+.5+rng.uniform(-.14, .14))/count
                at = a+(b-a)*t
                # Near a crossing follow the original opening. Leave larger
                # bends in the floodplain between fixed sites.
                room = np.clip(constraints.query(at)[0]/4, .22, 1)
                magnitude = min(2.15, length/count*rng.uniform(.085, .18))*room
                if rng.random() < .83:
                    side = -side
                knots.append(at+side*normal*magnitude)
        knots.append(b)
    knots = np.array(knots)
    u = station(knots)
    slopes = np.diff(knots, axis=0) / np.diff(u)[:,None]
    tangent = np.vstack((slopes[0], (slopes[1:]+slopes[:-1])*.5, slopes[-1]))
    samples = np.unique(np.r_[u, np.arange(0, u[-1], .55)])
    line = CubicHermiteSpline(u, knots, tangent)(samples)
    line[np.searchsorted(samples,u)] = knots
    return line


def fit(rows, strokes, network):
    """Build once on the master. Preserve the canonical atlas for all rules."""
    chart = read_chart('map-geography.js')
    bridges = read_chart('map-geo-bridges.js')['bridges']
    constraints = cKDTree(world([b['center'] for b in bridges.values()] + list(chart['cities'].values())))
    xy = {r['key']: np.array(r['points'])[:,:2] for r in rows}
    joins = confluences(xy)
    curves = {}
    for row in rows:
        key = row['key']
        width = row['points'][0][-1]
        if key not in RETRACE and width and key not in DENSE and key!='du:head':
            curves[key] = bend(key, xy[key], constraints)
    for key, join in joins.items():
        curves[key] = np.vstack((curves[key][:-1], section(curves['ziya'], join, xy['ziya'][-1])))
    curves['sui'] = np.vstack((curves['sui'][:-1], section(curves['si'], xy['si'][9], xy['si'][10])))
    for tag, key in RETRACE.items():
        a, b = xy[tag][[0,-1]]
        leg = section(curves[key], a, b).copy()
        if max(np.linalg.norm(leg[[0,-1]]-[a,b],axis=1))>2.5:
            raise ValueError(f'Check port distance {tag} on {key}')
        leg[0], leg[-1] = a,b
        curves[tag] = leg
    for row in rows:
        key = row['key']
        if key not in curves:
            continue
        p = curves[key]
        d = station(p)
        start, end = [row['points'][i][-1] for i in (0,-1)]
        widths = [start, end]
        if key=='ziya':
            i,j = [np.argmin(np.linalg.norm(p-q,axis=1)) for q in joins.values()]
            w = np.interp(d, [0,d[i],d[j],d[-1]], [start,2.56,3.04,3.47])
        else:
            w = np.interp(d,[0,d[-1]],widths)
        row['points'] = np.column_stack((p,w)).tolist()
    # Reuse the exact same curves on the clickable map, in the native
    # projection consumed by project-map.js. One lookup per distinct key.
    names = {endpoints(r['points']):r['id'] for r in network['reaches']}
    overlay = {}
    for tag,(mode,_) in strokes.items():
        if mode!='river' or tag not in chart['paths']:
            continue
        start, end = (CORNERS.get(k,k) for k in tag.split(':'))
        path = chart['paths'][tag]
        for direct in (True,False):
            raw = start+':'+end if direct else end+':'+start
            key = names.get(raw,raw)
            if key not in curves:
                continue
            line = curves[key] if direct else curves[key][::-1]
            native = forward(line/[26,-30]+[72,50])
            if np.max(np.linalg.norm(native[[0,-1]]-np.array(path)[[0,-1]],axis=1))>1.8:
                raise ValueError(f'Moved wharf on {key}')
            native[0], native[-1] = path[0], path[-1]
            overlay[tag] = simplify(native,.042).round(3).tolist()
            break
    return overlay
