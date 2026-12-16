"""Disaster 1.0. Only the campaign clock creates road interruptions.

Earthquake rates are experimental region/year probabilities, per thousand.
The geography is independent of political borders and winter weather. Drawing
one calendar slot per year keeps late starts from replaying missed events.
"""
from collections import defaultdict
from functools import lru_cache
import hashlib
from math import hypot
import re
from typing import NamedTuple

from . import seismic
from .errors import GameError

FIELD = 'disaster_rules_version'
POOL = 'road_disasters'
VERSION = 1
REGIONS = (
    (4, 'liaodong changli guonei lelang liaoxi liucheng xuantu daifang'),  # 辽东与海东
    (4, 'dai shanggu shuofang wuyuan xinxing yanmen youbeiping yunzhong yuyang'),  # 北部边塞
    (4, 'bohai fanyang hejian yan zhangwu zhongshan anping changshan guangping julu qinghe wei zhao'),  # 幽冀平原
    (8, 'dunhuang jincheng jiuquan wuwei xihai xijun xiping zhangye'),  # 河西与湟水
    (12, 'longxi nanan anding guangwei tianshui'),  # 陇右与陇山
    (10, 'beidi fengyi fufeng jingzhao xinping'),  # 关中与渭水
    (8, 'leping pingyang shangdang taiyuan xihe hedong'),  # 并州与河东
    (5, 'beihai donglai jinan lean leling pingyuan qi taishan chengyang dongguan donghai langya pengcheng xiapi'),  # 青徐与黄河下游
    (6, 'chenliu dongjun dongping henan henei hongnong jiyin liang lu shanyang yingchuan'),  # 中原与豫西
    (4, 'qiao hefei jiujiang runan ruyin yiyang_runan guangling'),  # 淮河流域
    (5, 'nanxiang nanyang xiangyang yiyang'),  # 南阳与汉水中游
    (12, 'hanzhong jiameng shangyong wudu xicheng xincheng yinping zitong'),  # 秦巴与汉中
    (9, 'bajun baxi dangqu fuling fuxian guanghan hanjia jiangyang qianwei shujun wenshan'),  # 成都平原与巴蜀
    (4, 'badong changsha guiyang hengyang jiangxia jianping lingling nanjun wuchang wuling xiangdong yidu yiling'),  # 荆湘与三峡
    (4, 'chaisang danyang lujiang poyang qichun wujun wuxing xindu yuzhang'),  # 江淮与江东
    (4, 'jianan kuaiji linchuan linhai luling'),  # 赣南与东南沿海
    (10, 'jianning yuexi yunnan nanguang zangke zhuti xinggu yongchang'),  # 南中高地
    (5, 'cangwu gaoliang hepu jiaozhi jiuzhen linhe nanhai rinan shian shixing yulin'),  # 岭南与交州
    (5, 'luzon yizhou zhuya'),  # 海岛
)
ZONES = {city: i for i, (_, cities) in enumerate(REGIONS) for city in cities.split()}


class RoadIndex(NamedTuple):
    curves: dict
    sections: dict
    routes: dict
    weights: dict


@lru_cache(maxsize=1)
def road_index():
    """Compile canonical authored strokes once, including access and reversed pieces.

    A physical identity comes from the first stable route/part/piece slot, not
    raw SVG bytes. Editing the curve without changing membership keeps the ID.
    Never infer junctions from line crossings.
    """
    from .march_preview import _route_geometry
    geometry = _route_geometry()
    ids, forward = {}, {}

    def pieces(parts):
        return tuple(dict.fromkeys(ids[piece['d']] for part in parts if part['mode'] == 'land'
                                   for piece in part['pieces']))

    for key, raw in sorted(geometry.items()):
        for i, part in enumerate(raw['parts']):
            if part['mode'] == 'land':
                for j, piece in enumerate(part['pieces']):
                    slot = f'{key}/{i}/{j}'
                    ids.setdefault(piece['d'], hashlib.sha256(slot.encode()).hexdigest()[:16])
        forward[key] = pieces(raw['parts'])
        sections = raw.get('city_sections', ())
        if len(sections) > 1:
            for start in range(len(sections)):
                for end in range(start+1, len(sections)+1):
                    forward[f'{key}@{start}-{end}'] = pieces(
                        part for s in sections[start:end] for part in s['parts'])
    reverse = defaultdict(set)
    for route, keys in forward.items():
        for key in keys:
            reverse[key].add(route)
    if len(set(ids.values())) != len(ids):
        raise ValueError('Road piece ID collision')
    weights = {}
    for path, piece in ids.items():
        values = [float(x) for x in re.findall(r'-?[0-9]+(?:[.][0-9]+)?', path)]
        weights[piece] = max(1, hypot(values[0]-values[-2], values[1]-values[-1]))
    return RoadIndex({value: key for key, value in ids.items()}, forward,
                     {key: frozenset(values) for key, values in reverse.items()}, weights)


def active(state):
    return getattr(state, 'extension', {}).get(POOL, {}).get('closures', ())


@lru_cache(maxsize=128)
def _expanded(pieces):
    index = road_index()
    return frozenset(route for p in pieces for route in index.routes[p])


def blocked(state):
    rows = active(state)
    return _expanded(frozenset(r['piece'] for r in rows)) if rows else frozenset()


def date_at(state, turn):
    months, period = divmod((state.day-1)//10 + turn-state.turn, 3)
    years, month = divmod(state.month - 1 + months, 12)
    return [state.year+years, month+1, period*10+1]


@lru_cache(maxsize=32)
def calendar(seed, year):
    """Independent, versioned deterministic stream. Never consumes state.rng."""
    schedule = defaultdict(list)
    for zone, (rate, _) in enumerate(REGIONS):
        raw = hashlib.sha256(f'road-quake/1/{seed}/{year}/{zone}'.encode()).digest()
        if int.from_bytes(raw[:8], 'big') % 1000 < rate:
            slot = int.from_bytes(raw[8:12], 'big') % 36
            mag = seismic.magnitude(int.from_bytes(raw[24:28], 'big') / 2**32)
            fraction = int.from_bytes(raw[28:], 'big') / 2**32
            schedule[slot].append((zone, int.from_bytes(raw[12:20], 'big'), mag, fraction))
    return {slot: tuple(values) for slot, values in schedule.items()}


def _draw(game, state):
    from . import route_network
    hits = calendar(state.seed, state.year).get((state.month-1)*3+(state.day-1)//10)
    if not hits:
        return []
    # Build the network once, before any earthquake closes a road. A shared
    # stroke gets exactly one exposure even if several routes traverse it.
    wanted = {zone: set() for zone, *_ in hits}
    index = road_index()
    coords = game.catalog.data['city_coordinates']
    lines = {}
    for route in route_network.effective(game.catalog.data['travel_routes'], state.cities,
                                         state.year, state.month):
        a, b = route['from'], route['to']
        if route['mode'] != 'land' or a not in state.cities or b not in state.cities:
            continue
        pieces = index.sections[route['id']]
        for zone in {ZONES.get(a), ZONES.get(b)} & wanted.keys():
            wanted[zone].update(pieces)
        length = sum(index.weights[p] for p in pieces)
        left = 0
        for piece in pieces:
            right = left + index.weights[piece]
            if piece not in lines or route['distance_km'] < lines[piece][0]['distance_km']:
                lines[piece] = (route, seismic.interpolate(coords[a], coords[b], left/length),
                                seismic.interpolate(coords[a], coords[b], right/length))
            left = right
    result = []
    for zone, choice, mag, fraction in hits:
        pool = wanted[zone]
        if not pool:
            continue
        epicentre = sorted(pool)[choice % len(pool)]
        towns, damage = seismic.survey(coords, state.cities, lines, epicentre, fraction, mag)
        for piece, route, degree, duration in damage:
            result.append(dict(id=f'quake-{state.year}-{zone}', source='earthquake', piece=piece,
                               route=route, start=state.turn, end=state.turn+duration,
                               magnitude=mag, intensity=degree, roads=len(damage), towns=towns))
    return result


def endpoints(route):
    from .march_preview import _route_geometry
    key, sep, span = route.partition('@')
    raw = _route_geometry()[key]
    if not sep:
        return raw['from'], raw['to']
    first, last = map(int, span.split('-'))
    return raw['city_sections'][first]['from'], raw['city_sections'][last-1]['to']


def _receipt(row):
    return dict(event=row['id'], piece=row['piece'], source=row['source'],
                duration=row['end']-row['start'], magnitude=row['magnitude'],
                intensity=row['intensity'], radius_km=round(seismic.RADII[row['magnitude']][0]),
                roads=row['roads'], towns=row['towns'])


def _emit(game, state, row, restored):
    from .events import emit
    emit(game, state, 'road_restored' if restored else 'road_interrupted',
         city_ids=endpoints(row['route']), audience='world', details=_receipt(row))


def configure(game, state, version):
    if type(version) is not int or version not in (0, VERSION):
        raise GameError('道路災害規則版本無效。')
    if version:
        state.extension[POOL] = dict(version=VERSION, settled_turn=0, closures=[])
        settle(game, state)


def settle(game, state):
    """Called at opening and only after the previous ten daily meals/moves."""
    pool = state.extension.get(POOL)
    if pool is None or pool['settled_turn'] == state.turn:
        return
    if pool['settled_turn'] != state.turn-1:
        raise ValueError('Road disaster clock')
    old = pool['closures']
    fresh = _draw(game, state)
    current = [row for row in old if row['end'] > state.turn] + fresh
    pool.update(closures=current, settled_turn=state.turn)
    remaining = {row['piece'] for row in current}
    for row in old:
        if row['piece'] not in remaining:
            _emit(game, state, row, True)
            remaining.add(row['piece'])
    # One announcement per epicentre, one marker per broken stroke.
    announced = set()
    for row in fresh:
        if row['id'] not in announced:
            _emit(game, state, row, False)
            announced.add(row['id'])


def validate(game, state):
    if POOL not in state.extension:
        return
    pool = state.extension[POOL]
    if (type(pool) is not dict or set(pool) != {'version', 'settled_turn', 'closures'}
            or type(pool['version']) is not int or pool['version'] != VERSION
            or type(pool['settled_turn']) is not int or pool['settled_turn'] != state.turn
            or type(pool['closures']) is not list or (pool['closures'] and len(pool['closures']) > 2*len(REGIONS)*len(road_index().curves))):
        raise ValueError('Road disaster version or clock')
    if not pool['closures']:
        return
    index = road_index()
    seen = set()
    for row in pool['closures']:
        if (type(row) is not dict or set(row) != {
                'id','source','piece','route','start','end','magnitude','intensity','roads','towns'}
                or not all(type(row[k]) is str for k in ('id','source','piece','route'))
                or row['source'] != 'earthquake' or (row['id'], row['piece']) in seen
                or not _valid_impact(game.catalog, row)
                or type(row['start']) is not int or type(row['end']) is not int
                or not 1 <= row['start'] <= state.turn < row['end'] <= row['start']+3
                or row['piece'] not in index.sections.get(row['route'], ())):
            raise ValueError('Road disaster closure')
        seen.add((row['id'], row['piece']))
        a, b = endpoints(row['route'])
        year, month, _ = date_at(state, row['start'])
        if (row['route'] not in game.catalog.disaster_land_routes
                or row['end']-row['start'] != seismic.repair_turns(
                    row['intensity'], game.catalog.disaster_land_routes[row['route']]['terrain'])
                or not {a,b} <= set(game.catalog.active_city_ids(year, month))):
            raise ValueError('Road disaster source or endpoints')


def validate_loaded(game, state):
    """Replay recent closures and the distinct start dates kept by the event log."""
    if POOL not in state.extension:
        return
    from types import SimpleNamespace
    history = {}

    def at(turn):
        if turn not in history:
            year, month, day = date_at(state, turn)
            then = SimpleNamespace(seed=state.seed, year=year, month=month, day=day, turn=turn,
                                   cities=game.catalog.active_city_ids(year, month))
            history[turn] = _draw(game, then)
        return history[turn]

    expected = [r for turn in range(max(1, state.turn-2), state.turn+1)
                for r in at(turn) if r['end'] > state.turn]
    if active(state) != expected:
        raise ValueError('Road disaster replay mismatch')
    for row in state.extension['events']['items']:
        if row['kind'] not in ('road_interrupted', 'road_restored'):
            continue
        d = row['details']
        restored = row['kind'] == 'road_restored'
        start = row['turn'] - (d['duration'] if restored else 0)
        if not any(_receipt(r) == d and list(endpoints(r['route'])) == row['city_ids'] for r in at(start)):
            raise ValueError('Road event replay mismatch')


def _valid_impact(catalog, row):
    mag, degree, roads, towns = (row.get(k) for k in ('magnitude', 'intensity', 'roads', 'towns'))
    return (type(mag) is int and mag in seismic.AREAS
            and type(degree) is int and 7 <= degree <= 5+len(seismic.AREAS[mag])
            and type(roads) is int and 1 <= roads <= len(road_index().curves)
            and type(towns) is list and len(towns) <= len(catalog.map_cities)
            and all(type(item) is list and len(item) == 2 and type(item[0]) is str
                    and item[0] in catalog.map_cities and type(item[1]) is int
                    and 6 <= item[1] <= 5+len(seismic.AREAS[mag]) for item in towns))


def validate_event(catalog, state, row):
    d = row['details']
    if (POOL not in state.extension or row['audience'] != 'world'
            or row['person_ids'] or row['factions'] or len(row['city_ids']) != 2
            or d.get('source') != 'earthquake' or type(d.get('piece')) is not str
            or type(d.get('duration')) is not int or not 1 <= d['duration'] <= 3
            or type(d.get('event')) is not str or not _valid_impact(catalog, d)
            or d.get('radius_km') != round(seismic.RADII[d['magnitude']][0])):
        raise ValueError('Road event payload')
    start = row['turn'] - (d['duration'] if row['kind'] == 'road_restored' else 0)
    year, month, day = date_at(state, start)
    slot = (month-1)*3+(day-1)//10
    if (start < 1 or date_at(state, row['turn']) != [row['year'],row['month'],row['day']]
            or not any(d['event'] == f'quake-{year}-{zone}' and mag == d['magnitude']
                       for zone, _, mag, _ in calendar(state.seed, year).get(slot, ()))
            or not any(r in catalog.disaster_land_routes and list(endpoints(r)) == row['city_ids']
                       for r in road_index().routes.get(d['piece'], ()))):
        raise ValueError('Road event location or calendar')


def at_stop(state, journey, city, upcoming):
    """Already on a leg? Finish it. Do not enter a new interrupted leg."""
    if city is None or upcoming is None or not active(state):
        return False
    denied = blocked(state)
    return any(leg['id'] in denied and {leg['from'],leg['to']} == {city, upcoming}
               for leg in journey['quote']['routes'])
