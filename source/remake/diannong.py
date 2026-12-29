"""Dated mainland seats. Keep the authored catalog and replay hashes intact."""
from hashlib import sha256
from math import ceil

from .diannong_data import ROADS, SHAPES

SEATS = {
    'piling': ('wujun', 234, '毗陵', [119.97, 31.77], [1107, 432]),
    'xiangcheng': ('yingchuan', 264, '襄城', [113.49, 33.85], [757, 365]),
}
DIVISOR = 4
WIKI = 'https://zh.wikisource.org/wiki/'


def _history(key):
    if key == 'piling':
        titles = [(234, '毗陵典農校尉', '毘陵典農校尉'), (281, '毗陵郡', '毘陵郡'), (311, '晉陵郡', '晋陵郡')]
        detail = ('嘉禾三年（234）起按獨立郡級區劃處理，治毗陵縣，領毗陵、武進、雲陽。'
                  '校尉始置年代有異說。太康二年（281）省校尉置毗陵郡，永嘉五年（311）避諱改晉陵郡。')
        ja = ('嘉禾三年（234）から呉郡より分立。毘陵県を治所とし、毘陵・武進・雲陽を管轄する。'
              '校尉の設置年には異説がある。281年に毘陵郡、311年に晋陵郡と改称。')
        sources = ['宋書/卷35', '晉書/卷015']
    else:
        titles = [(196, '襄城典農中郎將', '襄城典農中郎将'), (264, '襄城郡', '襄城郡')]
        detail = ('建安元年（196）許下興屯田，遊戲將襄城典農中郎將併入此期，隸潁川。'
                  '按咸熙元年（264）罷典農官改郡，治襄城，領襄城、定陵、昆陽、舞陽、父城、郟、繁昌七縣。'
                  '《晉書·地理志》另記泰始二年（266）置郡。')
        ja = ('許の屯田開始（196年）に合わせて潁川に襄城典農中郎将を置く。264年の典農官廃止で襄城郡に改め、'
              '襄城を治所とし、襄城・定陵・昆陽・舞陽・父城・郟・繁昌を管轄する。『晋書』地理志では266年に設置。')
        sources = ['三國志/卷04', '三國志/卷01', '三國志/卷23', '晉書/卷014']
    periods = [dict(from_date=[y, 10 if y == 196 else 1], zh=zh, ja=ja) for y, zh, ja in titles]
    names = [dict(from_date=r['from_date'], name=r['zh']) for r in periods]
    for row, following in zip(names, names[1:]):
        row['to_date'] = [following['from_date'][0]-1, 12]
    return dict(detail=detail, detail_ja=ja, sources=[WIKI + s for s in sources],
                administrative_names=periods, names=names, announce_name_changes=True)


def _road_id(parent, key):
    return f'{parent}:{key}:land'


def _physical(route):
    km, _, _, _, samples = ROADS[route]
    key = 'piling' if route == 'wu' else 'xiangcheng'
    return (_road_id(SEATS[key][0], key), round(km*1000), max(s[3] for s in samples))


TERRAIN = {_physical(route): row[-1] for route, row in ROADS.items()}
BORDERS = frozenset(tuple(sorted((s[0], key))) for key, s in SEATS.items())


def _connect(data, parent, city, epoch):
    key = city['id']
    route = 'wu' if key == 'piling' else ('xu' if epoch >= 22107 else 'yangdi')
    km, length, chord, ferries, _ = ROADS[route]
    road, _, peak = _physical(route)
    part = dict(mode='land', length_px=length, chord_px=chord, shape_ratio=round(max(1, length/chord), 9))
    edge = {'from': parent, 'to': key, 'mode': 'land', 'terrain': 'plain'}
    days = ceil(km/data['travel_rules']['speeds']['plain']) + ferries
    data['links'].append([parent, key])
    data['travel_routes'].append(dict(edge, id=road, distance_km=km, land_km=km, sea_km=0,
        days=days, altitude_km=0, bridge_days=ferries, transfer_days=0, peak_m=peak,
        timing_geometry=dict(schema='tk2-route-timing-v1', parts=[part])))
    origin = next(c['position'] for c in data['cities'] if c['id'] == parent)
    data['regional_roads'].append(dict(edge, draw=[dict(mode='land', points=[origin, city['position']])]))


def opening(data, digest):
    epoch = data['start_year'] * 100 + data['start_month']
    if (epoch not in SHAPES or not data['id'].startswith('mainland')
            or data.get('main_scenario', {}).get('group') == 'if'
            or not all(s[0] in data['active_cities'] for s in SEATS.values())):
        return digest
    data['diannong_seats'] = True
    ying = data['city_history']['yingchuan']
    ying['detail'] += ' 遊戲自196年十月許下屯田起，將襄城典農中郎將列於潁川，264年分置襄城郡。'
    ying['detail_ja'] = ying.get('detail_ja', '') + ' 196年10月の屯田開始から襄城典農中郎将を潁川に置き、264年に襄城郡を分立させます。'
    for key, (parent, year, label, coordinates, position) in SEATS.items():
        city = dict(id=key, name=label, position=list(position), terrain='plain')
        data['cities'].append(city)
        data['city_count'] += 1
        data['city_coordinates'][key] = list(coordinates)
        data['added_city_ids'].append(key)
        history = data['city_history'][key] = _history(key)
        history['garrisons'] = []
        data['city_foundings'][key] = dict(year=year, month=1, parent=parent, resource_divisor=DIVISOR,
            ownership='inherit_actual_parent_owner', basis='year_known_month_unspecified_january_game_boundary',
            source=history['sources'][0])
        data['city_profiles'][key] = dict(data['city_profiles'][parent], tier='normal', label='普通城',
            basis='diannong_district_split', reference_income=None, economy_source_ids=[])
        data['city_income'][key] = {k: v // DIVISOR for k, v in data['city_income'][parent].items()}
        if data['start_year'] >= year:
            data['active_cities'].append(key)
            data['initial_owners'][key] = data['initial_owners'][parent]
            history['opening'] = dict(owner=data['initial_owners'][key], basis='diannong_district_split',
                                      sources=history['sources'])
            data['initial_city_resources'][key] = dict(gold=0, grain=0, reserves=0)
        _connect(data, parent, city, epoch)
    return sha256(('diannong-v1:' + digest).encode()).hexdigest()


def register_roads(geometry):
    # The legacy board needs a stable identity for previews, earthquake
    # damage and repair orders. The two live cameras use the surveyed paths.
    for key, (parent, _, _, _, end) in SEATS.items():
        start = next(r['parts'][0]['start'] for r in geometry.values()
                     if r['from'] == parent and r['mode'] == 'land')
        path = f'M{start[0]} {start[1]}L{end[0]} {end[1]}'
        part = dict(mode='land', start=start, end=end, d=path, pieces=[dict(d=path)])
        geometry[_road_id(parent, key)] = {'from': parent, 'to': key, 'mode': 'land', 'parts': [part]}


def split_stocks(resources):
    # Mobilize first. No extra city grant and no change to officers' troops.
    for key, (parent, *_) in SEATS.items():
        if key in resources:
            for field in ('gold', 'grain', 'reserves'):
                share = resources[parent][field] // DIVISOR
                resources[key][field] = share
                resources[parent][field] -= share


def population_share(population):
    return population // (DIVISOR * 100) * 100
