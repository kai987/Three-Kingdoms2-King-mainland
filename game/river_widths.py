"""Offline river art. Widths in whole world units at the two ends of each stroke."""
from collections import defaultdict

import numpy as np

from build_geography import config, hydrography, register
from river_curves import fit, RETRACE, read_chart
from geographic_grid import forward, inverse, polygon
from geographic_routes import simplify, stroke


# These are cartographic classes, not historical measurements. Keep the scale
# continuous at survey joins, including the independent pre-diversion Huai mouth.
WIDTHS = {
    'Tongtian': (1.05, 2.0), 'Jinsha': (2.0, 3.95),
    'Chang Jiang': (3.95, 5.65), 'Yangtze': (5.65, 7.15),
    '1067 403:1105 409': (7.1, 7.55), 'estuary': (7.55, 8.05),
    'Yalong': (1.05, 3.38), 'dadu': (1.05, 2.55), 'qingyi_shu': (1, 1.65),
    'min_head': (1.1, 3.34), 'min:shujun:qianwei': (3.34, 3.54),
    'min:qianwei:nanguang': (3.54, 3.85),
    'tuo': (1.05, 2.07), 'chishui': (1, 1.74), 'wu': (1.12, 2.72),
    'jialing_head': (1.05, 1.9), 'jialing:jiameng:baxi': (1.9, 2.17),
    'jialing:baxi:dianjiang': (2.17, 3.86), 'jialing:dianjiang:bajun': (3.86, 4.21),
    'bailong': (1, 1.54), 'fu_head': (1, 3.38), 'fu:fuxian:dianjiang': (3.38, 3.81),
    'qu': (1.1, 2.36), 'ba_qu': (1, 1.54), 'qingjiang': (1, 2.07),
    'han:upper': (1.16, 3.81), 'dan': (1, 1.7), 'du:head': (.95, 1.18),
    'du': (1.24, 1.61), 'tangbai': (1, 2.02), 'tang': (1, 1.64),
    'lishui': (1, 1.88), 'zi': (1.08, 2.08), 'you': (1, 1.74),
    'yuan_head': (1.15, 2.6), 'yuan:wuling:dongting': (2.6, 3.04),
    'xiang_head': (1.13, 1.88), 'xiao': (1, 1.57), 'lei': (1, 1.65),
    'xiang:lingling:xiangdong': (1.88, 2.22), 'xiang:xiangdong:hengyang': (2.22, 2.44),
    'xiang:hengyang:changsha': (2.44, 2.87), 'xiang:changsha:yuan': (2.87, 3.19),
    'xiang:yuan:dongting': (3.19, 3.55), 'gan_head': (1.13, 2.04),
    'gan:luling:middle': (2.04, 2.65), 'gan:middle:yuzhang': (2.65, 3.11),
    'gan:yuzhang:poyang': (3.11, 3.38), 'gong': (1, 1.78), 'xiu': (1, 1.78),
    'fu_jiangxi': (1, 2.13), 'xin': (1.08, 2.06), 'rao': (.98, 1.73),
    'yuxi': (1.45, 2.02), 'qingyi': (1, 1.75),
    'huai:upper': (1.17, 4.13), 'ying': (1.13, 2.52), 'ru': (1.01, 1.98),
    'pi': (1, 1.82), 'shi': (.96, 1.53), 'fei': (1, 1.55),
    'wo_upper': (1.04, 2.03), 'wo:qiao:huai': (2.03, 2.91),
    'si': (1.08, 2.88), 'yi_shu': (1.06, 2.26), 'sui': (1, 1.93),
    'shu_old': (.96, 1.51), 'bian': (1.43, 2.05), 'hangou': (1.4, 1.4),
}

# Shared northern reaches. The Hai carries the combined flow downstream.
WIDTHS.update({
    'hai': (3.47, 3.88), 'zhang': (1.1, 2.54), 'fuyang': (.99, 1.76),
    'hutuo': (1.16, 2.29), 'ziya': (2.12, 3.47), 'daqing': (1.04, 2.04),
    'yang': (.97, 1.49), 'yongding': (1.09, 2.46), 'lu': (1.18, 2.24),
    'chaobai': (.98, 1.65), 'baigou': (1.38, 1.38),
    'quanzhou': (1.32, 1.32), 'pinglu': (1.32, 1.32),
    'yu': (3.2, 3.74), 'pearl:yulin:cangwu': (3.74, 4.42),
    'pearl:cangwu:nanhai': (4.42, 5.18), '1086 613:1104 620': (1.9, 2.57),
    'qian': (1.65, 3.92), 'liao': (1.85, 3.88), 'taizi': (1.31, 2.61),
    'taihu_east': (2.35, 2.65), 'shu_huai': (.95, 1.95),
})
# Other sparse tributaries use their previous cartographic class.
SPARSE = set("""
shule dang hei shiyang bayin keluke_out buha huangshui qin songkhram pampanga
da lo red_delta yi_luo yi_henan maqu_bai maqu_hei dahei su datong daxia tao
zuli qingshui kuye wuding yan fen wei_head jing bei_luo ba beipan gui bei dong
han_chao yalu datong_east daling biliu
""".split())
YELLOW = ('tongguan:hongnong', 'hongnong:hedong', 'hedong:henan', 'henan:henei',
          'henei:wei', 'wei:dongjun', 'dongjun:qinghe', 'qinghe:pingyuan',
          'pingyuan:jinan', 'wei-jin-mouth')
for i, reach in enumerate(YELLOW):
    WIDTHS['yellow:'+reach] = (3.88 + i*.186, 3.88 + (i+1)*.186)
for reach in ('fufeng:jingzhao', 'jingzhao:fengyi', 'fengyi:tongguan'):
    WIDTHS['wei:'+reach] = (3.21, 3.21)

# Parallel navigation records follow the same water. Anchor them without
# painting a second full-width channel. Some are keyed by legacy pier pairs.
PORTS = {
    'min:nanguang:jiangyang', '1050 401:1067 403', '605 455:710 426', '710 426:845 525',
    '996 379:1069 359', '1105 409:1113 409', '980 412:945 381', '1064 397:1031 375',
    '894 392:945 381', '996 379:1031 375', '856 417:894 392',
    '828 400:856 417', '1006 354:1031 375', '945 286:966 340', '966 340:1006 354',
    '835 341:875 347', '875 347:1006 354', '822 343:892 366', '1001 287:1006 354',
    '881 398:894 392', '767 359:881 398', '822 328:966 340',
}


class RiverArt:
    def __init__(self):
        self.lines = defaultdict(list)
        self.widths = WIDTHS.copy()

    def add(self, key, line, width):
        if key == 'huai:old-mouth':
            # The survey uses the same complete Huai twice.
            if not np.array_equal(self.lines['huai:upper'][0], line):
                raise ValueError('Huai survey changed')
            return
        if key in SPARSE:
            self.widths[key] = (max(1.12, width*.46), width*.93)
        if key in self.widths or key in PORTS or key in RETRACE or key.startswith(('yangtze:', 'han:', 'huai:')):
            self.lines[key].append(line)
        else:
            stroke(self.keep, line, width)

    def courses(self):
        missing = (self.widths.keys() | PORTS | RETRACE.keys()) - self.lines.keys()
        if missing:
            raise ValueError(f'Unregistered watercourses: {sorted(missing)}')
        for key, parts in self.lines.items():
            start, end = self.widths.get(key, (0, 0))
            # Jinsha has two sequential survey sections. The two Du sources
            # are independent, each ending at the same confluence.
            lengths = [np.linalg.norm(np.diff(p, axis=0), axis=1) for p in parts]
            length = sum(d.sum() for d in lengths)
            if any(d.sum() <= 0 for d in lengths):
                raise ValueError(f"Empty watercourse {key}")
            offset = 0
            for line, d in zip(parts, lengths):
                lon, lat = inverse(*line.T)
                station = np.r_[0, np.cumsum(d)]
                t = station / d.sum() if key == 'du:head' else (offset + station) / length
                width = start + (end - start) * t
                yield dict(key=key, points=np.column_stack(((lon-72)*26, (50-lat)*30, width)).tolist())
                offset += d.sum()


def river_art(cache, fetch):
    reg, land, paths, channels, strokes, *_ = register(cache, fetch)
    ink = RiverArt()
    hydrography(cache, fetch, reg, land, paths, channels, ink)
    # Keep lakes and neighbouring basins separate from the strokes being resized.
    rows = list(ink.courses())
    overlay = fit(rows, strokes, config('river-network'))
    lower_yellow(rows, overlay)
    jianghan(rows, overlay, ink.keep)
    return dict(lines=rows, keep=np.flatnonzero(ink.keep & land).tolist(),
                tidal=bohai()), overlay


def lower_yellow(rows, overlay):
    """Eastern Han lower Yellow. See docs/verification/map-315/README.md.

    Puyang is fixed. At Lijin the last river station is also the first sea station.
    The three intermediate stops are river transfers for the existing
    cities. Spline handles describe a corridor, not excavated riverbanks.
    Equal station spacing and shared tangents keep bends continuous.
    """
    from scipy.interpolate import CubicSpline

    course = (
        ('yellow:dongjun:qinghe', '825 273:873 245',
         [(1118.52,427.50), (1122.6,426.6), (1125.6,423.2), (1129.2,422.4),
          (1132.0,418.4), (1133.5,414.2), (1138.3,412.3), (1141.7,408.3),
          (1142.4,404.6), (1146.8,401.8), (1148.4,396.4)]),
        ('yellow:qinghe:pingyuan', '873 245:932 218',
         [(1149.0,394.1), (1151.9,391.0), (1155.2,390.9)]),
        ('yellow:pingyuan:jinan', '932 218:964 199',
         [(1158.3,388.2), (1162.1,387.3), (1164.7,383.8), (1169.1,382.4),
          (1173.0,383.2), (1176.1,381.2)]),
        ('yellow:wei-jin-mouth', '964 199:995 187',
         [(1180.92,381.9), (1185.7,380.3), (1188.6,376.7), (1192.1,376.0),
          (1195.2,377.3), (1198.4,376.7), (1200.6,375.2), (1203.9,375.6)]),
    )
    by_key = {row['key']:row for row in rows}
    guide = np.array([pt for _,_,ps in course for pt in ps])
    chain = np.r_[0.,np.linalg.norm(np.diff(guide,axis=0),axis=1).cumsum()]
    spline = CubicSpline(chain,guide,axis=0,bc_type='natural')
    index = 0
    for key,tag,points in course:
        end = min(index+len(points),len(chain)-1)
        a,b = chain[index],chain[end]
        line = spline(np.linspace(a,b,1+int(np.ceil((b-a)/.38))))
        old = by_key[key]['points']
        widths = np.linspace(old[0][2],old[-1][2],len(line))
        by_key[key]['points'] = np.column_stack((line,widths)).tolist()
        native = forward(line/[26,-30]+[72,50])
        if index == 0:
            native[0] = overlay[tag][0]
        overlay[tag] = simplify(native,.035).round(3).tolist()
        index = end
    by_key['964 199:995 186']['points'] = [[x,y,0.] for x,y in line]
    # The offshore waypoint remains identical. Only the river/sea transfer
    # moves, with a short tidal approach into the old bay. Never draw the
    # abandoned course all the way up to the modern delta.
    sea = '995 187:1017 177'
    outer = read_chart('map-geography.js')['paths'][sea][-1]
    approach = forward(np.array([[1205.7,374.6],[1207.2,372.1],[1208.0,368.6],
                                 [1208.6,363.7],[1208.7,357.9],[1209.1,351.8]])
                       /[26,-30]+[72,50])
    overlay[sea] = [overlay[tag][-1], *approach.round(3).tolist(), outer]


def bohai():
    """Early delta envelope, sampled on the same native grid as the coast.
    The central shore follows the Lijin corridor. The north/east edges
    close offshore, so neither endpoint forms a cut across dry land.
    """
    edge = np.array([(1181,330),(1186,348),(1191,357),(1191.8,361.6),
                     (1194.3,364.7),(1196.9,370.2),(1200.1,371.6),
                     (1203.3,376.4),(1208.6,378.1),(1212.9,376.7),
                     (1217.6,378.5),(1220.1,374.8),(1223.1,372.2),
                     (1226.4,366.1),(1233,362),(1233,337),(1214,329)])
    cells = np.zeros((512,676),bool)
    polygon(cells,forward(edge/[26,-30]+[72,50]),True)
    return np.flatnonzero(cells).tolist()


def jianghan(rows, overlay, keep):
    """Late Han floodplain. Neither seasonal lake arms nor the Xia and
    Yong distributaries create new military routes. See map-317 sources.
    """
    from scipy.interpolate import CubicSpline, PchipInterpolator
    def channel(points):
        knots = np.array(points)
        s = np.r_[0.,np.linalg.norm(np.diff(knots[:,:2],axis=0),axis=1).cumsum()]
        stations = np.unique(np.r_[s,np.arange(0,s[-1],.32)])
        xy = CubicSpline(s,knots[:,:2],bc_type='natural')(stations)
        width = PchipInterpolator(s,knots[:,2])(stations)
        return np.column_stack((xy,width))

    # Drop only the coarse inherited lake marks in this basin. The new
    # lake margins go through the painter's ordinary stone and reed pass.
    j,i = np.where(keep)
    lon,lat = inverse(i*2+1,j*2+1)
    old = (lon>113.05)&(lon<114.08)&(lat>30.15)&(lat<30.86)
    keep[j[old],i[old]] = False
    lines = {r['key']:r for r in rows}
    han = np.array(lines['han:upper']['points'])
    tag = '710 426:845 525'
    lane = np.array(lines[tag]['points'])
    # A common river and shipping station below Zhongxiang. Hold the
    # upstream reach, keep a northerly lower Han and reach the north side
    # of Lushan. Keep the three-way ferry exactly shared with the Yangtze.
    start = np.linalg.norm(han[:,:2]-[1053.2,568.1],axis=1).argmin()
    cut = np.linalg.norm(lane[:,:2]-han[start,:2],axis=1).argmin()
    assert np.linalg.norm(lane[cut,:2]-han[start,:2]) < .05
    mouth = lines['yangtze:hankou:wuchang']['points'][0][:2]
    lower = channel([han[start],(1054.5,571.3,3.26),(1058.6,574.6,3.31),
                     (1059.8,578.0,3.34),(1063.8,579.6,3.37),(1066.9,581.8,3.46),
                     (1071.6,581.3,3.48),(1075.6,582.5,3.57),(1079.4,580.4,3.61),
                     (1083.1,580.7,3.65),(1085.6,578.5,3.68),(1089.0,578.2,3.71),
                     (1091.7,580.4,3.73),(1095.4,581.0,3.78),(*mouth,3.81)])
    lines['han:upper']['points'] = np.vstack([han[:start],lower]).tolist()
    route = np.vstack([lane[:cut,:2], lower[:,:2]])
    lines[tag]['points'] = np.column_stack([route,np.zeros(len(route))]).tolist()
    original = read_chart('map-geography.js')['paths'][tag]
    projected = forward(route/[26,-30]+[72,50])
    projected[0],projected[-1] = original[0],original[-1]
    overlay[tag] = simplify(projected,.03).round(3).tolist()
    # Skip the small backtrack where the old Hankou survey doubled back.
    main = lines['Yangtze']['points']
    k = np.linalg.norm(np.array(main)[:,:2]-mouth,axis=1).argmin()
    assert np.linalg.norm(np.array(main[k][:2])-mouth) < .7
    main[k][:2] = mouth
    # Widths describe dry-season channels, pools and intermittent lagoons,
    # not an estimate of discharge. Keep natural levees to the west and
    # between the alternating lobes east of ancient Huarong.
    features = {
        'xia:huarong':[(1048.1,594.0,1.8),(1052.2,592.1,1.67),(1055.8,592.9,1.54),
                       (1059.3,592.4,1.4),(1062.7,590.0,1.4),(1066.0,590.3,1.53),
                       (1070.8,588.2,1.65),(1074.6,588.2,1.68),(1076.6,585.8,1.57),(1075.6,582.5,1.64)],
        'yong:marsh':[(1049.3,600.7,1.55),(1053.4,599.8,1.53),(1056.4,598.1,1.35),
                      (1060.5,598.9,1.3),(1064.3,597.1,1.12),(1068.1,597.7,1.2)],
        'yunmeng:west':[(1059.3,592.4,1.1),(1061.6,594.5,2.7),(1064.6,594.1,1.55),
                        (1067.2,596.5,3.83),(1070.0,597.3,2.4),(1072.5,596.8,1.0)],
        'yunmeng:east':[(1074.6,588.2,1.0),(1076.2,591.7,2.5),(1079.2,592.6,4.9),
                        (1082.4,591.7,3.8),(1084.3,594.3,5.2),(1083.7,596.9,2.5),(1086.6,599.0,1.23)],
        'yunmeng:south':[(1066.5,603.9,1.3),(1069.8,602.7,3.85),(1073.6,601.9,2.63),
                         (1075.9,599.6,5.66),(1079.8,598.4,3.5),(1082.7,600.9,1.86)],
        'yunmeng:north':[(1070.4,588.4,1.2),(1071.5,590.9,2.9),(1073.0,592.6,1.6)],
        'yunmeng:shoal':[(1061.6,600.9,.84),(1063.6,601.9,2.17),(1065.8,601.2,.73)],
    }
    for key,controls in features.items():
        rows.append(dict(key=key,points=channel(controls).tolist()))
