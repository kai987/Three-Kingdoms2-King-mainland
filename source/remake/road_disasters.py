"""Disaster 1.0 through 1.14. Only the campaign clock creates road interruptions.

Legacy rates below are per thousand per region-year. Version 2 has its own
off-road sources and calendar in seismic_belts. Neither stream consumes the
campaign RNG, and a late start never replays past slots.
"""
from collections import defaultdict
from functools import lru_cache
import hashlib
from math import hypot
import re
from typing import NamedTuple

from . import quake_losses, seismic, seismic_belts as belts, seismic_recovery as recovery
from . import seismic_cascades as cascades, seismic_damage
from .errors import GameError
from . import canals, seismic_field, regional_hazards, historical_disasters, epidemics

FIELD = 'disaster_rules_version'
POOL = 'road_disasters'
VERSION = 1
RECOVERY_VERSIONS = (recovery.VERSION, *belts.AFTERSHOCK_VERSIONS)
LOSS_VERSIONS = (quake_losses.VERSION, *RECOVERY_VERSIONS)
BELT_VERSIONS = (belts.VERSION, *LOSS_VERSIONS)
VERSIONS = (VERSION, *BELT_VERSIONS)
REGIONS = (
    (4, 'liaodong changli guonei lelang liaoxi liucheng xuantu daifang'),  # 辽东与海东
    (4, 'dai shanggu shuofang shangjun dingxiang wuyuan xinxing yanmen youbeiping yunzhong yuyang'),  # 北部边塞
    (4, 'bohai fanyang hejian yan zhangwu zhongshan anping changshan guangping julu qinghe wei zhao'),  # 幽冀平原
    (8, 'dunhuang jincheng jiuquan wuwei xihai xijun xiping zhangye'),  # 河西与湟水
    (12, 'longxi nanan anding guangwei tianshui'),  # 陇右与陇山
    (10, 'beidi fengyi fufeng jingzhao xinping'),  # 关中与渭水
    (8, 'leping pingyang shangdang taiyuan xihe hedong'),  # 并州与河东
    (5, 'beihai donglai jinan lean leling pingyuan qi taishan chengyang dongguan donghai langya pengcheng xiapi'),  # 青徐与黄河下游
    (6, 'chenliu dongjun dongping henan henei hongnong jiyin liang lu shanyang yingchuan xiangcheng'),  # 中原与豫西
    (4, 'qiao hefei jiujiang runan ruyin yiyang_runan guangling'),  # 淮河流域
    (5, 'nanxiang nanyang xiangyang yiyang'),  # 南阳与汉水中游
    (12, 'hanzhong jiameng shangyong wudu xicheng xincheng yinping zitong'),  # 秦巴与汉中
    (9, 'bajun baxi dangqu fuling fuxian guanghan hanjia jiangyang qianwei shujun wenshan'),  # 成都平原与巴蜀
    (4, 'badong changsha guiyang hengyang jiangxia jianping lingling nanjun wuchang wuling xiangdong yidu yiling'),  # 荆湘与三峡
    (4, 'chaisang danyang lujiang poyang qichun wujun piling wuxing xindu yuzhang'),  # 江淮与江东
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


@lru_cache(maxsize=10)
def road_index(full_world=False, station=None, historic=False):
    """Compile canonical authored strokes once, including access and reversed pieces.

    A physical identity comes from the first stable route/part/piece slot, not
    raw SVG bytes. Editing the curve without changing membership keeps the ID.
    Never infer junctions from line crossings.
    """
    from .march_preview import _route_geometry, _world_geometry
    base = _route_geometry()
    geometry = _world_geometry(station) if full_world else base
    if not historic:
        from .historic_roads import NEW, RUXU
        geometry = {k:r for k,r in geometry.items() if k not in NEW and k!=RUXU}
    if station:
        # A different garrison changes only four single-piece curves. Keep
        # section IDs, closure membership and every shared road unchanged.
        original = road_index(True, historic=historic) if historic else road_index(True)
        curves, weights = original.curves.copy(), original.weights.copy()
        from .xiyu import MEASURED
        for key in MEASURED[station]:
            piece, = original.sections[key]
            path = curves[piece] = geometry[key]['parts'][0]['d']
            weights[piece] = chord(path)
        return original._replace(curves=curves, weights=weights)
    ids, forward = {}, {}

    def pieces(parts):
        return tuple(dict.fromkeys(ids[piece['d']] for part in parts if part['mode'] == 'land'
                                   for piece in part['pieces']))

    # New shared docks must not steal the physical identity stored in old
    # closures and repair orders (e.g. Qiao and Hefei at Jiujiang).
    from .map_211_legacy import EXTRA
    for key in sorted(geometry, key=lambda k: (k not in base, k in EXTRA, k)):
        raw = geometry[key]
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
    weights = {piece: chord(path) for path,piece in ids.items()}
    return RoadIndex({value: key for key, value in ids.items()}, forward,
                     {key: frozenset(values) for key, values in reverse.items()}, weights)


def chord(path):
    values = [float(x) for x in re.findall(r'-?[0-9]+(?:[.][0-9]+)?', path)]
    return max(1, hypot(values[0]-values[-2], values[1]-values[-1]))


def catalog_index(catalog):
    if catalog.data.get('historic_roads'):
        return road_index(bool(catalog.data.get('full_world')),catalog.data.get('xiyu_station'),True)
    if not catalog.data.get('full_world'):
        return road_index()
    station = catalog.data.get('xiyu_station')
    return road_index(True, station) if station else road_index(True)


def active(state):
    pool = getattr(state, 'extension', {}).get(POOL, {})
    rows = pool.get('closures', ())
    repaired = pool.get('field', {}).get('repairs')
    if not repaired:
        return rows
    return [row for row in rows if row['start'] > repaired.get(row['piece'], 0)]


@lru_cache(maxsize=128)
def _expanded(pieces):
    # Closures only carry piece IDs. The superset resolves both save formats.
    index = road_index(True,historic=True)
    return frozenset(route for p in pieces for route in index.routes[p])


_NO_BLOCKS = frozenset()


def blocked(state):
    ext = getattr(state,'extension',{})
    posts = ext.get('strategy_council',{}).get('road_posts')
    natural = _natural_blocks(state)
    if not posts:
        return natural
    return natural.union(edge for row in posts.values() if row['until']>state.turn for edge in row['edges'])


def _natural_blocks(state):
    # Route queries also run in campaigns without disasters. Read the live
    # pool once, retaining only the immutable piece-to-route expansion.
    pool = getattr(state, 'extension', {}).get(POOL)
    if not pool:
        return _NO_BLOCKS
    water = pool.get('waterways')
    if not pool.get('closures'):
        return frozenset(water) if water else _NO_BLOCKS
    rows = active(state)
    land = _expanded(frozenset(r['piece'] for r in rows)) if rows else _NO_BLOCKS
    return land.union(water) if water else land


def waterways(state):
    return getattr(state, 'extension', {}).get(POOL, {}).get('waterways', {})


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
    hits = calendar(state.seed, state.year).get((state.month-1)*3+(state.day-1)//10)
    if not hits:
        return []
    wanted = {zone: set() for zone, *_ in hits}
    lines = _lines(game, state, wanted)
    coords = game.catalog.data['city_coordinates']
    result = []
    for zone, choice, mag, fraction in hits:
        pool = wanted[zone]
        if not pool:
            continue
        epicentre = sorted(pool)[choice % len(pool)]
        towns, damage = seismic.survey(coords, state.cities, lines, epicentre, fraction, mag)
        result.extend(_closures(state.turn, f'quake-{state.year}-{zone}', mag, towns, damage))
    return result


def _lines(game, state, wanted=None):
    from .historic_roads import NEW as HISTORIC
    # All simultaneous shocks share one pre-interruption network.
    from . import route_network
    index = catalog_index(game.catalog)
    coords = game.catalog.data['city_coordinates']
    lines = {}
    for route in route_network.effective(game.catalog.data['travel_routes'], state.cities,
                                         state.year, state.month):
        a, b = route['from'], route['to']
        if route['mode'] != 'land' or a not in state.cities or b not in state.cities:
            continue
        pieces = index.sections[route['id']]
        # V1 samples a fixed list by ordinal. New corridors still take
        # damage, but must not relocate historic epicentres for a given seed.
        if wanted is not None and route['id'] != 'fufeng:wudu:land' and route['id'] not in HISTORIC:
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
    return lines


def _closures(turn, event, mag, towns, damage):
    return [dict(id=event, source='earthquake', piece=piece, route=route,
                 start=turn, end=turn+duration, magnitude=mag, intensity=degree,
                 roads=len(damage), towns=towns) for piece, route, degree, duration in damage]


def _impacts(game, state, version):
    if version == VERSION:
        return _draw(game, state), []
    slot = (state.month-1)*3+(state.day-1)//10
    hits = belts.shocks_at(state.seed, state.year, slot, state.turn, version,
                           version in belts.COASTAL_VERSIONS and 'yamatai' in state.cities)
    if not hits:
        return [], []
    lines = _lines(game, state) if any(belts.radii(q.magnitude, q.depth)[0] for q in hits) else {}
    coords = game.catalog.data['city_coordinates']
    cities = sorted(state.cities)
    result, reports = [], []
    for shock in hits:
        towns, damage = belts.survey(coords, cities, lines, shock)
        report = shock.receipt(state.year)
        reports.append(dict(report, towns=towns, roads=len(damage)))
        result.extend(_closures(state.turn, report['event'], shock.magnitude, towns, damage))
    return result, reports


def _source(state, turn, event):
    year, month, day = date_at(state, turn)
    slot = (month-1)*3+(day-1)//10
    version = state.extension[POOL]['version']
    return next((q for q in belts.shocks_at(state.seed, year, slot, turn, version, belts.world_enabled(state))
                 if q.event_id(year) == event), None)


def endpoints(route):
    from .march_preview import _shape
    key, sep, span = route.partition('@')
    raw = _shape(key)
    if not sep:
        return raw['from'], raw['to']
    first, last = map(int, span.split('-'))
    return raw['city_sections'][first]['from'], raw['city_sections'][last-1]['to']


def _receipt(state, row):
    if row['id'].startswith('belt-'):
        shock = _source(state, row['start'], row['id'])
        radius = belts.radii(shock.magnitude, shock.depth)[0]
    else:
        radius = seismic.RADII[row['magnitude']][0]
    return dict(event=row['id'], piece=row['piece'], source=row['source'],
                duration=row['end']-row['start'], magnitude=row['magnitude'],
                intensity=row['intensity'], radius_km=round(radius),
                roads=row['roads'], towns=row['towns'])


def _emit(game, state, row, restored):
    from .events import emit
    emit(game, state, 'road_restored' if restored else 'road_interrupted',
         city_ids=endpoints(row['route']), audience='world', details=_receipt(state, row))


def configure(game, state, version):
    if type(version) is not int or version not in (0, *VERSIONS):
        raise GameError('道路災害規則版本無效。')
    if version:
        state.extension[POOL] = dict(version=version, settled_turn=0, closures=[])
        if version in belts.COASTAL_VERSIONS:
            state.extension[POOL]['canal_paid'] = {}
        if version in RECOVERY_VERSIONS:
            state.extension[POOL][recovery.FIELD] = {}
        if version in cascades.VERSIONS:
            state.extension[POOL].update(aftermath={}, waterways={})
        if version in belts.FIELD_VERSIONS:
            state.extension[POOL]['field'] = seismic_field.empty()
        if version in belts.REGIONAL_VERSIONS:
            state.extension[POOL]['regional'] = regional_hazards.empty()
        if version in belts.HISTORY_VERSIONS:
            state.extension[POOL]['chronicle'] = []
        if version in belts.EPIDEMIC_VERSIONS:
            state.extension[POOL][epidemics.FIELD] = {}
        settle(game, state)


def settle(game, state, monthly_losses=()):
    """Called at opening and only after the previous ten daily meals/moves."""
    pool = state.extension.get(POOL)
    if pool is None or pool['settled_turn'] == state.turn:
        return
    if pool['settled_turn'] != state.turn-1:
        raise ValueError('Road disaster clock')
    if pool['version'] in belts.COASTAL_VERSIONS:
        canals.settle(game, state, pool['canal_paid'])
    linked = pool['version'] in belts.LINKED_VERSIONS
    if linked:
        # Apply water once before seismic losses so their offsets see it.
        monthly_losses = regional_hazards.advance(game, state, ())
    previous = active(state)
    old = pool['closures']
    fresh, reports = _impacts(game, state, pool['version'])
    current = [row for row in old if row['end'] > state.turn] + fresh
    pool.update(closures=current, settled_turn=state.turn)
    if pool['version'] in belts.FIELD_VERSIONS:
        seismic_field.open_period(pool)
    remaining = {row['piece'] for row in current}
    for row in previous:
        if row['piece'] not in remaining:
            _emit(game, state, row, True)
            remaining.add(row['piece'])
    # One announcement per epicentre, one marker per broken stroke.
    if reports:
        from .events import emit
        for report in reports:
            if pool['version'] in LOSS_VERSIONS:
                quake_losses.apply(game, state, report)
            if pool['version'] in RECOVERY_VERSIONS:
                recovery.record(state, report)
            emit(game, state, 'earthquake', audience='world', details=report,
                 city_ids=[city for city, _ in report['towns']])
    if pool['version'] in cascades.VERSIONS:
        seismic_damage.advance(game, state, pool, reports, monthly_losses)
    if state.extension.get('public_granary', {}).get('version') == 2:
        from . import granary_safety
        granary_safety.settle(game, state)
    if pool['version'] in belts.REFUGEE_VERSIONS:
        from . import refugees
        refugees.advance(game, state, regional_hazards.current(state))
    elif pool['version'] in RECOVERY_VERSIONS:
        recovery.advance(game, state)
    if pool['version'] in belts.FIELD_VERSIONS:
        seismic_field.settle(game, state, reports, fresh)
    if not linked and pool['version'] in belts.REGIONAL_VERSIONS:
        regional_hazards.advance(game,state,monthly_losses)
    if pool['version'] in belts.HISTORY_VERSIONS:
        historical_disasters.advance(game, state)
    if pool['version'] in belts.EPIDEMIC_VERSIONS:
        epidemics.advance(game, state)
    if reports:
        return
    announced = set()
    for row in fresh:
        if row['id'] not in announced:
            _emit(game, state, row, False)
            announced.add(row['id'])


def validate(game, state):
    if POOL not in state.extension:
        return
    pool = state.extension[POOL]
    fields = {'version', 'settled_turn', 'closures'}
    if type(pool) is dict and pool.get('version') in belts.COASTAL_VERSIONS:
        fields.add('canal_paid')
        canals.validate(state, pool.get('canal_paid'))
    if type(pool) is dict and pool.get('version') in RECOVERY_VERSIONS:
        fields.add(recovery.FIELD)
    if type(pool) is dict and pool.get('version') in cascades.VERSIONS:
        fields.update((cascades.FIELD, 'waterways'))
    if type(pool) is dict and pool.get('version') in belts.FIELD_VERSIONS:
        fields.add('field')
    if type(pool) is dict and pool.get('version') in belts.REGIONAL_VERSIONS:
        fields.add('regional')
    if type(pool) is dict and pool.get('version') in belts.HISTORY_VERSIONS:
        fields.add('chronicle')
    if type(pool) is dict and pool.get('version') in belts.EPIDEMIC_VERSIONS:
        fields.add(epidemics.FIELD)
    if (type(pool) is not dict or set(pool) != fields
            or type(pool['version']) is not int or pool['version'] not in VERSIONS
            or type(pool['settled_turn']) is not int or pool['settled_turn'] != state.turn
            or type(pool['closures']) is not list):
        raise ValueError('Road disaster version or clock')
    if pool['version'] in RECOVERY_VERSIONS:
        recovery.validate(state, pool)
    if pool['version'] in belts.EPIDEMIC_VERSIONS:
        epidemics.validate(state)
    if pool['version'] in cascades.VERSIONS:
        seismic_damage.validate(game.catalog, state, pool)
    if pool['version'] in belts.FIELD_VERSIONS:
        seismic_field.validate(state, pool)
    if pool['version'] in belts.REGIONAL_VERSIONS:
        regional_hazards.validate(state,pool['regional'])
    if not pool['closures']:
        return
    index = catalog_index(game.catalog)
    sources = REGIONS if pool['version'] == VERSION else belts.BELTS
    if belts.world_enabled(state):
        sources += belts.WORLD_BELTS
    # Two possible parent years. Per parent an active three-turn window
    # contains at most three starts, including the mainshock itself.
    starts = 3 if pool['version'] in belts.AFTERSHOCK_VERSIONS else 1
    if len(pool['closures']) > 2*starts*len(sources)*len(index.curves):
        raise ValueError('Road disaster closure count')
    seen, opened = set(), {}
    for row in pool['closures']:
        if (type(row) is not dict or set(row) != {
                'id','source','piece','route','start','end','magnitude','intensity','roads','towns'}
                or not all(type(row[k]) is str for k in ('id','source','piece','route'))
                or row['source'] != 'earthquake' or (row['id'], row['piece']) in seen
                or not _valid_impact(game.catalog, row, pool['version'])
                or type(row['start']) is not int or type(row['end']) is not int
                or not 1 <= row['start'] <= state.turn < row['end'] <= row['start']+3
                or row['piece'] not in index.sections.get(row['route'], ())):
            raise ValueError('Road disaster closure')
        seen.add((row['id'], row['piece']))
        a, b = endpoints(row['route'])
        year, month, _ = date_at(state, row['start'])
        if (year, month) not in opened:
            opened[year, month] = set(game.catalog.active_city_ids(year, month))
        if (row['route'] not in game.catalog.disaster_land_routes
                or row['end']-row['start'] != seismic.repair_turns(
                    row['intensity'], game.catalog.disaster_land_routes[row['route']]['terrain'])
                or not {a,b} <= opened[year, month]):
            raise ValueError('Road disaster source or endpoints')


def validate_loaded(game, state):
    """Replay recent closures and the distinct start dates kept by the event log."""
    if POOL not in state.extension:
        return
    from types import SimpleNamespace
    history = {}
    version = state.extension[POOL]['version']

    def at(turn):
        if turn not in history:
            year, month, day = date_at(state, turn)
            then = SimpleNamespace(seed=state.seed, year=year, month=month, day=day, turn=turn,
                                   cities=game.catalog.active_city_ids(year, month))
            history[turn] = _impacts(game, then, version)
        return history[turn]

    expected = [r for turn in range(max(1, state.turn-2), state.turn+1)
                for r in at(turn)[0] if r['end'] > state.turn]
    if version in belts.FIELD_VERSIONS:
        seismic_field.validate_loaded(game, state, at)
    if state.extension[POOL]['closures'] != expected:
        raise ValueError('Road disaster replay mismatch')
    seen = set()
    sequences = {}
    items = state.extension['events']['items']
    for row in items:
        if row['kind'] == 'earthquake':
            d = row['details']
            if version in LOSS_VERSIONS:
                quake_losses.validate(game.catalog, state, row, replay=True)
                d = {key: value for key, value in d.items() if key not in ('losses', recovery.FIELD)}
            if d['event'] in seen or d not in at(row['turn'])[1]:
                raise ValueError('Earthquake event replay mismatch')
            if version in belts.AFTERSHOCK_VERSIONS:
                if 'aftershock' in d:
                    parent = d['aftershock']
                    sequences[parent['event']] = row['turn']-parent['delay']
                elif d['magnitude'] >= belts.MIN_MAIN:
                    sequences[d['event']] = row['turn']
            seen.add(d['event'])
            continue
        if row['kind'] not in ('road_interrupted', 'road_restored'):
            continue
        d = row['details']
        restored = row['kind'] == 'road_restored'
        start = row['turn'] - (d['duration'] if restored else 0)
        if not any(r['piece'] == d['piece'] and _receipt(state, r) == d
                   and list(endpoints(r['route'])) == row['city_ids'] for r in at(start)[0]):
            raise ValueError('Road event replay mismatch')
    if version in RECOVERY_VERSIONS:
        recovery.validate_loaded(state, items)
    if version in belts.REFUGEE_VERSIONS:
        from . import refugees
        refugees.validate_loaded(game, state)
    if version in cascades.VERSIONS:
        seismic_damage.validate_loaded(game.catalog, state, items)
    if version in belts.REGIONAL_VERSIONS:
        regional_hazards.validate_loaded(game,state,items)
    if version in belts.HISTORY_VERSIONS:
        historical_disasters.validate(game,state)
    if version in belts.EPIDEMIC_VERSIONS:
        epidemics.validate(state, replay=True)
    if version in BELT_VERSIONS:
        # Earlier receipts may have rolled off the bounded log. Within the
        # replay window require even the quakes that did not break any road.
        from .events import LIMIT
        cutoff = items[0]['turn'] if len(items) == LIMIT else 0
        # A parent or a sibling may be older than the three-turn road
        # window. Check each retained family once without another land survey.
        for parent, start in sequences.items():
            if start > cutoff and parent not in seen:
                raise ValueError('Missing mainshock report')
            year, month, day = date_at(state, start)
            slot = (month-1)*3 + (day-1)//10
            for child in belts.children(state.seed, year, slot, parent, belts.world_enabled(state)):
                turn = start + child.parent.delay
                if cutoff < turn <= state.turn and child.event_id(year) not in seen:
                    raise ValueError('Missing aftershock report')
        for turn, (_, reports) in history.items():
            if turn > cutoff and any(d['event'] not in seen for d in reports):
                raise ValueError('Missing earthquake report')


def _valid_impact(catalog, row, version, *, report=False):
    mag, degree, roads, towns = (row.get(k) for k in ('magnitude', 'intensity', 'roads', 'towns'))
    if type(mag) is not int:
        return False
    if version == VERSION:
        if mag not in seismic.AREAS:
            return False
        maximum = 5+len(seismic.AREAS[mag])
    else:
        if not 55 <= mag <= 80:
            return False
        maximum = 9 if mag >= 66 else 8 if mag >= 60 else 7
    minimum = 0 if report else 1
    return ((report or type(degree) is int and 7 <= degree <= maximum)
            and type(roads) is int and minimum <= roads and (not roads or roads <= len(catalog_index(catalog).curves))
            and type(towns) is list and len(towns) <= len(catalog.map_cities)
            and all(type(item) is list and len(item) == 2 and type(item[0]) is str
                    and item[0] in catalog.map_cities and type(item[1]) is int
                    and 6 <= item[1] <= maximum for item in towns))


def validate_event(catalog, state, row):
    d = row['details']
    version = state.extension.get(POOL, {}).get('version')
    report = row['kind'] == 'earthquake'
    if (version not in VERSIONS or row['audience'] != 'world'
            or row['person_ids'] or row['factions'] or type(d.get('event')) is not str
            or not _valid_impact(catalog, d, version, report=report)
            or date_at(state, row['turn']) != [row['year'], row['month'], row['day']]):
        raise ValueError('Earthquake event payload')
    if report:
        shock = _source(state, row['turn'], d['event']) if version in BELT_VERSIONS else None
        if (not shock or type(d.get('origin')) is not dict
                or not all(type(v) is int for v in d['origin'].values())
                or any(d.get(k) != v for k, v in shock.receipt(row['year']).items())
                or row['city_ids'] != [city for city, _ in d['towns']]):
            raise ValueError('Earthquake source or calendar')
        if shock.parent:
            parent = d['aftershock']
            if (type(parent) is not dict or type(parent['delay']) is not int
                    or type(parent['magnitude']) is not int):
                raise ValueError('Aftershock timing')
        elif 'aftershock' in d:
            raise ValueError('Unexpected aftershock metadata')
        if version in RECOVERY_VERSIONS:
            quake_losses.validate(catalog, state, row)
            recovery.validate_event(d)
        elif recovery.FIELD in d:
            raise ValueError('Unexpected recovery report')
        elif version == quake_losses.VERSION:
            quake_losses.validate(catalog, state, row)
        elif 'losses' in d:
            raise ValueError('Unexpected earthquake losses')
        return
    if (len(row['city_ids']) != 2 or d.get('source') != 'earthquake'
            or type(d.get('piece')) is not str or type(d.get('radius_km')) is not int
            or type(d.get('duration')) is not int or not 1 <= d['duration'] <= 3):
        raise ValueError('Road event payload')
    start = row['turn'] - (d['duration'] if row['kind'] == 'road_restored' else 0)
    if (start < 1 or not any(r in catalog.disaster_land_routes and list(endpoints(r)) == row['city_ids']
                             for r in catalog_index(catalog).routes.get(d['piece'], ()))):
        raise ValueError('Road event location or date')
    if version in BELT_VERSIONS:
        shock = _source(state, start, d['event'])
        if (row['kind'] != 'road_restored' or not shock or d['magnitude'] != shock.magnitude
                or d['radius_km'] != round(belts.radii(shock.magnitude, shock.depth)[0])):
            raise ValueError('Belt road event source')
    else:
        year, month, day = date_at(state, start)
        slot = (month-1)*3+(day-1)//10
        if (d['radius_km'] != round(seismic.RADII[d['magnitude']][0])
                or not any(d['event'] == f'quake-{year}-{zone}' and mag == d['magnitude']
                           for zone, _, mag, _ in calendar(state.seed, year).get(slot, ()))):
            raise ValueError('Road event calendar')


def at_stop(state, journey, city, upcoming, field_index=None):
    """Only versions 7 and later can stop a column inside a newly damaged leg."""
    if field_index is not None or seismic_field.enabled(state):
        index = field_index if field_index is not None else seismic_field.barriers(state)
        return any(index) and seismic_field.obstruction(state, journey, index) is not None
    if city is None or upcoming is None or not (active(state) or waterways(state)
            or getattr(state,'extension',{}).get('strategy_council',{}).get('road_posts')):
        return False
    denied = blocked(state)
    return any(leg['id'] in denied and {leg['from'],leg['to']} == {city, upcoming}
               for leg in journey['quote']['routes'])
