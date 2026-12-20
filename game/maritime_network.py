"""Map 2.11. Compile shared sailing lanes once, outside the scenario loop."""
import json
from collections import defaultdict
from copy import deepcopy
from functools import lru_cache
from heapq import heappop, heappush
from math import hypot
from pathlib import Path

from build_atlas_water import surface, W
from route_timing import kilometers

CONFIG = Path(__file__).resolve().parent / 'config'
NETWORK = json.loads((CONFIG / 'maritime-211.json').read_text())
HISTORY = dict(basis='史載通航與水系的遊戲概化，港位、航段、通行月份及速度為遊戲設定。',
               sources=['https://zh.wikisource.org/wiki/三國志/卷' + n for n in ('01', '08', '47')])


HUAI_HISTORY = dict(
    basis='依淮泗、鴻溝及邗溝水運記載取主要平原航段。接駁港、方向分段與速度屬遊戲估算。',
    sources=['https://zx.huaian.gov.cn/col/14069_277241/art/m/17460288/1747637401495hPy2hIzP.html',
             'https://chiculture.org.hk/tc/china-five-thousand-years/2558',
             'https://zh.wikisource.org/zh-hant/三國志/卷28'])


def navigator():
    """Use the painted ocean mask. Prefer a little clearance off headlands."""
    mask, _ = surface()
    sea = {(i % W, i // W) for i in mask}

    @lru_cache(None)
    def pin(x, y):
        origin = x//2, y//2
        if origin in sea:
            return origin
        for radius in range(1, 30):
            candidates = [(u, v) for u in range(origin[0]-radius, origin[0]+radius+1)
                          for v in range(origin[1]-radius, origin[1]+radius+1) if (u, v) in sea]
            if candidates:
                return min(candidates, key=lambda p: ((2*p[0]+1-x)**2 + (2*p[1]+1-y)**2, p))
        raise ValueError(f'Port too far inland {x} {y}')

    offsets = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]

    @lru_cache(None)
    def penalty(x, y):
        return sum((x+dx*r, y+dy*r) not in sea for r in (1, 2, 3) for dx, dy in offsets)

    @lru_cache(None)
    def sail(start, end):
        queue, previous, best = [(0, 0, start)], {}, {start: 0}
        while queue:
            _, cost, point = heappop(queue)
            if cost > best[point]:
                continue
            if point == end:
                cells = [end]
                while cells[-1] != start:
                    cells.append(previous[cells[-1]])
                # Never remove a turn at a narrow channel.
                cells.reverse()
                result = []
                for i, (x, y) in enumerate(cells):
                    if 0 < i < len(cells)-1:
                        u, v = cells[i-1], cells[i+1]
                        if (u[0]+v[0], u[1]+v[1]) == (2*x, 2*y):
                            continue
                    result.append([2*x+1, 2*y+1])
                return result
            x, y = point
            for dx, dy in offsets:
                q = x+dx, y+dy
                if q not in sea or (x+dx, y) not in sea or (x, y+dy) not in sea:
                    continue
                value = cost + hypot(dx, dy) + penalty(*q)*.35
                if value < best.get(q, float('inf')):
                    previous[q], best[q] = point, value
                    heappush(queue, (value+hypot(end[0]-q[0], end[1]-q[1]), value, q))
        raise ValueError(f'Unreachable sea section {start}-{end}')

    return pin, sail


def sea_graph():
    pin, sail = navigator()
    pins = {name: pin(*row[:2]) for name, row in NETWORK['nodes'].items()}
    graph = defaultdict(dict)
    for line in NETWORK['coasts']:
        names = line.split()
        for a, b in zip(names, names[1:]):
            # Keep the six existing Jiangsu measurements for in-flight orders.
            # The display fairways are resampled against the historical coast.
            path = NETWORK['surveyed'].get(f'{a}:{b}') or sail(pins[a], pins[b])
            if path[0] != [2*v+1 for v in pins[a]] or path[-1] != [2*v+1 for v in pins[b]]:
                raise ValueError(f'Stale survey terminals {a}-{b}')
            if len(path) < 2:
                raise ValueError(f'Coincident ports {a}-{b}')
            graph[a][b], graph[b][a] = path, path[::-1]
    return graph


def passage(graph, start, end):
    queue = [(0, [start])]
    seen = set()
    while queue:
        distance, path = heappop(queue)
        a = path[-1]
        if a == end:
            return path
        if a in seen:
            continue
        seen.add(a)
        for b in graph[a]:
            cost = kilometers(NETWORK['nodes'][a][2:4], NETWORK['nodes'][b][2:4])
            heappush(queue, (distance+cost, path+[b]))
    raise ValueError(f'Unconnected coasts {start}-{end}')


def channels():
    bends = json.loads((CONFIG/'river-bends-29.json').read_text())
    bends['tributaries'] = {**json.loads((CONFIG/'atlas-28.json').read_text())['rivers'],
                            **bends['tributaries']}
    # Reuse the chartered Huai trunk. Index sections downstream, so
    # upstream connections reverse both the geometry and the speed choice.
    west = [[816,432], *bends['reaches']['huai:runan:wo'], [904,386]]
    arms = {
        'huai_west': west[5:10],
        'huai_east': [*west[9:], *bends['reaches']['huai:wo:jiujiang'], [945,381]],
        'huai_mid': [[945,381], *bends['reaches']['huai:jiujiang:xiapi'], [996,379]],
        'huai_lower': bends['unserved']['huai:old-mouth'],
    }
    for key, knots in arms.items():
        bends['tributaries'][key] = ['淮水', None, 4.8, knots]
    return bends


def build_routes(data):
    bends = channels()
    positions = {c['id']: c['position'] for c in data['cities']}
    trunk = {p['reach_id']: p for r in data['travel_routes'] if r['id'] == 'danyang:wujun:river'
             for p in r['draw'] if p['mode'] == 'river'}

    def reach(key):
        if key in trunk:
            return deepcopy(trunk[key])
        if key in bends['unserved']:
            water, points = key.split(':')[0], bends['unserved'][key]
        else:
            water, i, j = key.split(':')
            line = bends['tributaries'][water][3]
            i, j = int(i), int(j)
            points = line[i:j+1] if i < j else line[j:i+1][::-1]
        return dict(mode='river', river_id='huai' if water.startswith('huai_') else water, reach_id=key, points=points)

    def route(a, b, mode, parts, geo, **kwargs):
        draw = [dict(mode='land', points=[positions[a], parts[0]['points'][0]]), *parts,
                dict(mode='land', points=[parts[-1]['points'][-1], positions[b]])]
        if any(l['points'][-1] != r['points'][0] for l, r in zip(draw, draw[1:])):
            raise ValueError(f'Broken water approach {a}-{b}')
        return {'id': f'{a}:{b}:{mode}', 'from': a, 'to': b, 'mode': mode, 'terrain': mode,
                'geo': geo, 'draw': draw, 'maritime': True, 'history': HISTORY, **kwargs}

    for a, b, year, keys, geo in NETWORK['rivers']:
        parts, segments = list(map(reach, keys)), []
        for part in parts:
            key, water = part['reach_id'], part['river_id']
            name = bends['tributaries'][key.split(':')[0]][0]
            _, start, end = key.split(':')
            segments.append(dict(reach_id=key, river_id=water, name_tc=name, name_ja=name,
                                 speed_key='yangtze' if water=='huai' else 'xiang', downstream_from=a if int(start) < int(end) else b))
        entry = route(a, b, 'river', parts, geo, river_segments=segments)
        if parts[0]['river_id'] in {'si', 'bian', 'sui', 'wo_upper', 'ying', 'ru', 'fei'}:
            entry['history'] = HUAI_HISTORY
        if year:
            entry['availability'] = {'from': [year, 1]}
        yield entry

    graph, nodes = sea_graph(), NETWORK['nodes']

    def approach(city, port):
        parts = [reach(key) for key in NETWORK['outlets'].get(city, ())]
        if parts and parts[-1]['points'][-1] != port:
            parts[-1]['points'] = [*parts[-1]['points'], port]
        return parts

    for a, targets in NETWORK['voyages'].items():
        for b in targets:
            names = passage(graph, *('hai' if city in ('bohai', 'zhangwu') else city for city in (a, b)))
            sea = [dict(mode='sea', points=graph[x][y]) for x, y in zip(names, names[1:])]
            outward = approach(a, sea[0]['points'][0])
            inward = approach(b, sea[-1]['points'][-1])
            parts = outward + sea + [dict(p, points=p['points'][::-1]) for p in reversed(inward)]
            geo = [nodes[name][2:4] for name in names]
            banks = [nodes[a][4:] if a in nodes and nodes[a][4:] else
                     {'bohai': [116.88,38.31], 'zhangwu': [116.77,38.68]}.get(a, geo[0]),
                     nodes[b][4:] or geo[-1]]
            yield route(a, b, 'sea', parts, geo, banks=banks, discovery_candidate=False)


def add_navigation(data, routes):
    for faction in data['factions']:
        if faction['id'] in NETWORK['standards']:
            faction['standard'] = NETWORK['standards'][faction['id']]
    data['travel_routes'].extend(deepcopy(routes))
    data['sea_routes'].extend(deepcopy(r) for r in routes if r['mode'] == 'sea')
