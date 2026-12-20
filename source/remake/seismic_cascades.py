"""Disaster 1.5 source and time filters. All probabilities are game parameters.

Inputs are the immutable scenario, the actual shock receipts and the previous
turn's outstanding warnings. Never consume the campaign RNG or roll on view.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from hashlib import sha256
from math import cos, hypot, radians

from . import seismic_belts

VERSION = seismic_belts.CASCADE_VERSION
VERSIONS = seismic_belts.CASCADE_VERSIONS
FIELD = 'aftermath'
TIMES = dict(lake=2, slope=3, water=3, embers=1, port=2)
SECONDARY = dict(landslide='slide', debris_flow='debris', fire='fire', flood='breach')
CAUSES = frozenset(('shaking', 'liquefaction', 'slide', 'fire', 'breach', 'debris',
                    'lake', 'backwater', 'outburst', 'drained', 'tsunami', 'spread', 'illness'))


def chance(seed, turn, city, name, rate):
    stream = f'disaster-1.5|{seed}|{turn}|{city}|{name}'
    return int.from_bytes(sha256(stream.encode()).digest()[:4], 'big') % 10000 < rate


@dataclass
class Exposure:
    degree: int = 0
    wave: int = 0
    causes: set = field(default_factory=set)
    grain: int = 0
    people: int = 0
    damage: int = 0


def geography(data):
    """Index only authored directions and ports, independent of route availability."""
    ports, reaches, outlets = defaultdict(set), defaultdict(set), defaultdict(list)
    for route in (*data.get('sea_routes', ()), *data.get('exploration_routes', ())):
        if route['mode'] == 'sea':
            for key in (route['from'], route['to']):
                ports[key].add(route['id'])
    for route in data.get('river_routes', ()):
        for segment in route['river_segments']:
            reaches[segment['reach_id']].add(route['id'])
        if len(route['river_segments']) == 1:
            segment = route['river_segments'][0]
            a, b = route['from'], route['to']
            if segment['downstream_from'] not in (a, b):
                continue
            if segment['downstream_from'] == b:
                a, b = b, a
            outlets[a].append((segment['distance_km'], b, segment['reach_id']))
    # One blockage on the nearest named downstream reach. Include longer
    # through services sharing that reach, not other tributaries at the port.
    rivers = {}
    for key, choices in outlets.items():
        _, target, reach = min(choices)
        rivers[key] = (target, tuple(sorted(reaches[reach])))
    return {key: tuple(sorted(ids)) for key, ids in ports.items()}, rivers


def interruptions(catalog, ledger):
    locks = {}
    ports, rivers = catalog.seismic_waterways
    for key, site in ledger.items():
        timers = site['timers']
        for hazard in ('port', 'lake'):
            if hazard in timers:
                routes = ports[key] if hazard == 'port' else rivers[key][1]
                for route in routes:
                    locks[route] = max(locks.get(route, 0), timers[hazard])
    return locks


def waves(catalog, cities, report, seed, turn):
    """Offshore corridor masks, not a coastline or an inundation simulation."""
    mag, origin = report['magnitude'], report['origin']
    if mag < 70 or origin['depth'] > 40:
        return
    lon, lat = origin['lon']/100, origin['lat']/100
    belt = report['event'].split('-', 2)[2].split('-after-')[0]
    offshore = (belt in ('manila', 'luzon-east', 'nankai', 'sunda') or belt == 'taiwan-ne' and lon >= 122
                or belt == 'taiwan-east' and lon >= 121.9
                or belt == 'bohai' and 119.2 <= lon <= 120.4 and 38 < lat < 39.5
                or belt == 'qiongzhou' and 20.1 <= lat <= 20.3)
    if not offshore or not chance(seed, turn, report['event'], 'uplift', 2000+(mag-70)*700):
        return
    radius = 140 + 35*(mag-70)
    ports, _ = catalog.seismic_waterways
    for key in sorted(ports):
        if key not in cities:
            continue
        x, y = catalog.data['city_coordinates'][key]
        km = seismic_belts.KM*hypot((x-lon)*cos(radians((y+lat)/2)), y-lat)
        if km <= radius:
            yield key, 1 + int(km <= radius*.65) + int(km <= radius*.35 and mag >= 75)


def collect(catalog, cities, seed, turn, month, reports, previous, *, weather=None):
    """Reduce concurrent sources and delayed flows before any new loss is charged."""
    impacts = defaultdict(Exposure)
    ports, rivers = catalog.seismic_waterways
    for report in reports:
        for (key, degree), loss in zip(report['towns'], report['losses']):
            hit = impacts[key]
            hit.degree = max(hit.degree, degree)
            hit.grain += loss['grain_loss']
            hit.people += loss['population_loss']
            hit.damage += loss['damage_added']
            if degree >= 7 or loss.get('extra_damage'):
                hit.causes.add('shaking')
            if loss['secondary'] != 'none':
                hit.causes.add(SECONDARY[loss['secondary']])
        for key, scale in waves(catalog, cities, report, seed, turn):
            hit = impacts[key]
            hit.wave = max(hit.wave, scale)
            hit.causes.add('tsunami')

    # Only pre-existing timers tick. A new blockage cannot break in this pass.
    following = {}
    for key, timers in previous.items():
        if not timers:
            continue
        remaining = {k: n-1 for k, n in timers.items() if n > 1}
        following[key] = remaining
        water = weather.get(key) if weather else None
        wet = water == 'flood' if water else rainy(catalog, key, month)
        if timers.get('lake') == 2:
            impacts[key].causes.add('backwater')
        elif timers.get('lake') == 1:
            if chance(seed, turn, key, 'burst', 7500 if wet else 3500):
                impacts[rivers[key][0]].causes.add('outburst')
            else:
                impacts[key].causes.add('drained')
        if 'slope' in timers and wet and chance(seed, turn, key, 'rain', 3200):
            impacts[key].causes.add('debris')
            remaining.pop('slope', None)

    for key, hit in impacts.items():
        if hit.degree >= 7:
            if (key in catalog.disaster_river_cities or key in ports) and (
                    catalog.map_cities[key]['terrain'] == 'plain'
                    and chance(seed, turn, key, 'liquefaction', 1500*(hit.degree-6))):
                hit.causes.add('liquefaction')
            if ('slide' in hit.causes or 'debris' in hit.causes) and (
                    key in rivers and rivers[key][0] in cities and not previous.get(key, {}).get('lake')
                    and chance(seed, turn, key, 'lake', 4000+1000*(hit.degree-7))):
                hit.causes.add('lake')
    return impacts, following


def rainy(catalog, key, month):
    return (4 if catalog.data['city_coordinates'][key][1] < 30 else 6) <= month <= 9


def illness_risk(wet, preparedness, revised):
    # Basis points. Full protection cannot remove exposure in a crowded camp.
    base = 55 if wet else 30
    floor = (5 if wet else 3) if revised else 0
    return floor*100 + (base-floor)*(100-preparedness)


def local(catalog, seed, turn, month, key, hit, timers, remaining, relief, preparedness, *, water=None, revised=False):
    """Player relief, new safety works and actual shelter damage affect the next roll."""
    causes = hit.causes
    wet = water == 'flood' if water else rainy(catalog, key, month)
    if 'embers' in timers and relief['damage'] and chance(
            seed, turn, key, 'wind', (20 if wet else 55)*(100-preparedness)):
        causes.add('spread')
    if ('water' in timers and relief['waiting'] >= 100 and relief['damage']
            and (relief['cutoff'] or relief['waiting'] >= 500)):
        risk = illness_risk(wet, preparedness, revised)
        if chance(seed, turn, key, 'illness', risk):
            causes.add('illness')
            remaining.pop('water', None)
    for hazard, cause in (('slope', 'slide'), ('lake', 'lake'), ('port', 'tsunami'), ('embers', 'fire')):
        if cause in causes:
            remaining[hazard] = TIMES[hazard]
    if hit.degree >= 7 or causes & {'tsunami', 'breach', 'debris', 'backwater', 'outburst'}:
        remaining['water'] = TIMES['water']
