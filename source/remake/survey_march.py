"""Join the dated GIS survey to immutable campaign catalogs at new-game time.

The unmodified catalog remains available to replay saves from earlier versions.
The native, WASM and reference planners all receive the same measured routes.
"""
from copy import copy
from hashlib import sha256
from math import ceil

from . import bohai_channel, bohai_survey, outlet_survey, plateau_march, zhouhu
from .survey_march_data import BASE, DATED, VERSION


# Keep the previous survey immutable for replay. Only one river price
# changes. The adjacent bridge removes one DEM sample on the Yulin road.
# Both measurements are independently reproduced in tools/map-564/check.py.
PEARL = 'cangwu:nanhai:river'
PEARL_WATER = [['river', 235.5539, 60.8713, 0, 0, 1, 52.0952]]
GUANGXIN = {PEARL: (BASE[PEARL][0], PEARL_WATER)}
for _key in ('cangwu:yulin:land', 'gaoliang:yulin:land', 'gaoliang:yulin:land@0-2',
             'gaoliang:yulin:land@1-2'):
    _access, _water = BASE[_key]
    _bridge = _access[-1]
    GUANGXIN[_key] = ([*_access[:-1], [*_bridge[:3], 189, *_bridge[4:]]], _water)


PUNJAB = 'taxila:mathura:land'
# Same vertices, distance and elevation. Five bank-to-bank ferries identified
# by the new survey instead of two. Earlier saves retain their old timing.
PUNJAB_ACCESS = [[*BASE[PUNJAB][0][0][:4], 5, BASE[PUNJAB][0][0][5]]]


def identity(original, previous=False, *, punjab=False, prior_bohai=False, prior_south=False, prior_outlets=False):
    if not previous and not prior_bohai:
        old = identity(original, punjab=punjab, prior_bohai=True)
        forks = sha256(f'{old}:bohai-1:{bohai_survey.VERSION}'.encode()).hexdigest()
        if prior_south:
            return forks
        south = sha256(f'{forks}:south-1:{bohai_channel.VERSION}'.encode()).hexdigest()
        if prior_outlets:
            return south
        return sha256(f'{south}:outlets-1:{outlet_survey.VERSION}'.encode()).hexdigest()
    if not previous and punjab:
        return sha256(('survey-3:' + VERSION + ':guangxin-1:punjab-1:' + original).encode()).hexdigest()
    if not previous:
        return sha256(('survey-2:' + VERSION + ':guangxin-1:' + original).encode()).hexdigest()
    return sha256(('survey-1:' + VERSION + ':' + original).encode()).hexdigest()


def metric(mode, row):
    _, length, _, _, _, chord = row
    return dict(mode=mode, length_px=length, chord_px=chord,
                shape_ratio=round(max(1, length/chord), 9) if chord else 1)


def river(leg, rows, rules):
    # The Daqing reach ends at the first junction. Two chart pieces
    # continue along the Lu. The Hai has just one flow rule for both pieces.
    segments = leg['river_segments']
    lengths = [s[1] for s in rows]
    if len(segments) != len(rows):
        assert leg['id'] in ('zhangwu:yan:river', 'bohai:zhangwu:hai:river')
        last = len(segments)-1
        lengths = lengths[:last] + [sum(lengths[last:])]
    leg['river_segments'] = [dict(s, distance_km=round(d, 1)) for s, d in zip(segments, lengths)]
    duration = 0
    for s in leg['river_segments']:
        downstream = s['downstream_from']
        flow = 'still' if downstream is None else 'downstream' if downstream == leg['from'] else 'upstream'
        duration += s['distance_km']/rules['river_speeds'][s['speed_key']][flow]
    leg['river_km'] = round(sum(s['distance_km'] for s in leg['river_segments']), 1)
    return ceil(duration) + rules['river_embark_days']


def sea(leg, rows, rules):
    sea_indexes = [i for i, s in enumerate(rows) if s[0] == 'sea']
    if not sea_indexes:
        # A coastal service may share a single estuary path with inland boats.
        sea_indexes = list(range(len(rows)))
    start, end = sea_indexes[0], sea_indexes[-1]+1
    out, back = (sum(s[1] for s in section) for section in (rows[:start], rows[end:]))
    leg['sea_km'] = round(sum(s[1] for s in rows[start:end]), 1)
    days = ceil(leg['sea_km']/rules['speeds']['sea']) + rules['embark_days']
    if out or back or 'inland_days' in leg:
        speed = rules['river_speeds']['yangtze']
        leg['river_km'] = round(out+back, 1)
        leg['inland_stages'] = [[ceil(a/speed['downstream']), ceil(b/speed['upstream'])]
                                for a, b in ((out, back), (back, out))]
        leg['inland_days'] = [sum(stage) for stage in leg['inland_stages']]
        days += leg['inland_days'][0]
    return days


def price(road, access, water, rules):
    """Price one private route from its compiled survey, including altitude."""
    land = round(sum(s[0] for s in access), 1)
    extra = round(sum(s[2] for s in access), 3)
    road.update(land_km=land, sea_km=0, altitude_km=extra, peak_m=max(s[3] for s in access),
                bridge_days=sum(s[4] for s in access))
    metrics = [metric('land', row) for row in access]
    if water:
        river_boat = road['mode'] == 'river'
        open_water = any(section[0] == 'sea' for section in water)
        metrics[1:1] = [metric('river' if river_boat else kind if open_water else 'sea', row)
                        for kind, *row in water]
        days = ceil((land+extra)/rules['speeds']['plain'])
        days += (river if river_boat else sea)(road, water, rules)
    else:
        speed = rules['speeds'][road['terrain']]
        days = max(1, ceil((land+extra)/speed))
    road['timing_geometry'] = dict(schema='tk2-route-timing-v1', parts=metrics)
    road['transfer_days'] = sum(a['mode'] != b['mode'] for a, b in zip(metrics, metrics[1:]))
    road['distance_km'] = round(land + road['sea_km'] + road.get('river_km', 0), 1)
    road['days'] = days + road['bridge_days'] + road['transfer_days']
    if 'plateau' in road:
        road['plateau'] = dict(road['plateau'], peak=road['peak_m'],
            normal=ceil(land/speed)+road['bridge_days'],
            estimates={a: plateau_march.estimate(road['id'], a, road['days'])
                       for a in (road['from'], road['to'])})


def apply(base, previous=False, *, prior_punjab=False, prior_bohai=False, prior_south=False, prior_outlets=False):
    data = base.data
    if not data['id'].startswith('mainland') or len(data.get('travel_routes', ())) < 400:
        return base
    catalog = copy(base)
    # A preview or a previous session may already have resolved route indexes.
    for name in ('disaster_land_routes', 'marked_land_routes', 'infrastructure_routes',
                 'coastal_survey', 'seismic_waterways', 'climate'):
        catalog.__dict__.pop(name, None)
    punjab = bool(data.get('full_world')) and not previous and not prior_punjab
    prior_bohai = previous or prior_punjab or prior_bohai
    catalog.sha256 = identity(base.sha256, previous, punjab=punjab, prior_bohai=prior_bohai,
                              prior_south=prior_south, prior_outlets=prior_outlets)
    catalog.data = data.copy()
    if not prior_bohai:
        catalog.data['bohai_forks'] = True
        if prior_south:
            catalog.data['prior_south'] = True
        elif prior_outlets:
            catalog.data['prior_outlets'] = True
    if previous:
        catalog.data['prior_guangxin'] = True
    rules = catalog.data['travel_rules'] = dict(data['travel_rules'],
        geometry_sha256=catalog.sha256, distance_policy='Dated GIS polyline lengths. Land speed by elevation.')
    epoch = str(data['start_year']*100 + data['start_month'])
    dated = DATED.get(epoch, {})
    updated = {}

    def measure(original):
        key = original['id']
        if key in updated:
            return updated[key]
        if 'xiyu_station' in original:
            # Already priced on the dated station path. Never join the V8 line.
            return original
        if key == 'gaya:zhouhu:sea':
            access, water = zhouhu.MEASURED
        elif punjab and key == PUNJAB:
            access, water = PUNJAB_ACCESS, []
        elif not previous and key in GUANGXIN:
            access, water = GUANGXIN[key]
        elif key in BASE:
            access, water = dated.get(key, BASE[key])
        else:
            return original
        road = original.copy()
        if not prior_bohai:
            if key in bohai_survey.ACCESS:
                profile = bohai_survey.ACCESS.get(epoch+':'+key, bohai_survey.ACCESS[key])
                access = [*access[:-1], profile]
            if key in bohai_survey.ICE:
                # Replace only the Bohai end. Preserve dated access, the
                # opposite river stages and all offshore legs beyond West.
                south = bohai_survey.SOUTH if prior_south else bohai_channel.SOUTH
                if not prior_south:
                    road['south_channel'] = True
                water = ([*south, *water[3:]] if original['from'] == 'bohai'
                         else [*water[:-3], *reversed(south)])
                road['bohai_south'] = True
            if not prior_south and not prior_outlets and key in outlet_survey.REPLACEMENTS:
                water = list(water)
                for pos, section in outlet_survey.REPLACEMENTS[key]:
                    water[pos] = outlet_survey.PROFILES[section]
                road['revised_outlets'] = True
        updated[key] = road
        if 'transit_variants' in road:
            road['transit_variants'] = [measure(v) for v in original['transit_variants']]
        price(road, access, water, rules)
        return road

    for group in ('travel_routes', 'exploration_routes', 'sea_routes', 'river_routes'):
        if group in data:
            catalog.data[group] = [measure(route) for route in data[group]]
    return catalog
