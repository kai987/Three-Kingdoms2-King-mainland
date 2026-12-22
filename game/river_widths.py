"""Offline river art. Widths in whole world units at the two ends of each stroke."""
from collections import defaultdict

import numpy as np

from build_geography import config, hydrography, register
from river_curves import fit, RETRACE
from geographic_grid import forward, inverse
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
    return dict(lines=rows, keep=np.flatnonzero(ink.keep & land).tolist()), overlay


def lower_yellow(rows, overlay):
    """Eastern Han lower Yellow. See docs/verification/map-315/README.md.

    The endpoints at Puyang and the coastal cell are physical anchors.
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
         [(1180.92,381.9), (1185.7,380.3), (1188.5,376.3), (1188.4,372.1),
          (1192.5,368.5), (1196.0,363.4), (1201.2,362.6), (1206.651,357.312)]),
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
        if end == len(chain)-1:
            native[-1] = overlay[tag][-1]
        overlay[tag] = simplify(native,.035).round(3).tolist()
        index = end
    by_key['964 199:995 186']['points'] = [[x,y,0.] for x,y in line]
