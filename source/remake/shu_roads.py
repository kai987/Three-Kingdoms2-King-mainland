"""The Chencang approach via the Wudu staging area. Never retrofit old marches."""
from hashlib import sha256
from math import ceil

from .chencang_data import GEOMETRY, SURVEY

ROAD = 'fufeng:wudu:land'
KM, LENGTH, CHORD, CROSSINGS, SAMPLES = SURVEY
PEAK = max(point[3] for point in SAMPLES)
PHYSICAL = ROAD, round(KM*1000), PEAK


def opening(data, digest):
    if not data['id'].startswith('mainland') or not {'fufeng', 'wudu'} <= set(data['active_cities']):
        return digest
    a, b = 'fufeng', 'wudu'
    points = {city['id']: city['position'] for city in data['cities']}
    edge = dict(mode='land', terrain='mountain', **{'from': a, 'to': b})
    part = dict(mode='land', length_px=LENGTH, chord_px=CHORD, shape_ratio=round(LENGTH/CHORD, 9))
    days = ceil(KM / data['travel_rules']['speeds']['mountain']) + CROSSINGS
    data['links'].append([a, b])
    data['regional_roads'].append(dict(edge, id=ROAD, draw=[dict(mode='land', points=[points[a], points[b]])]))
    data['travel_routes'].append(dict(edge, id=ROAD, distance_km=KM, land_km=KM, sea_km=0,
        days=days, bridge_days=CROSSINGS, transfer_days=0, altitude_km=0, peak_m=PEAK,
        timing_geometry=dict(schema='tk2-route-timing-v1', parts=[part])))
    data['transit_control'][ROAD] = [a, b]
    data['chencang_road'] = True
    return sha256(f'{digest}:chencang:{GEOMETRY}:{SURVEY}'.encode()).hexdigest()


def register(geometry):
    # Stable legacy board endpoints for disaster IDs. The dated GIS supplies
    # the full terrain and both directions of the path in the map renderer.
    a, b = 'fufeng', 'wudu'
    def start(key):
        return next(r['parts'][0]['start'] for r in geometry.values()
                    if r['from']==key and r['mode']=='land')
    origin, end = start(a), start(b)
    d = f'M{origin[0]} {origin[1]}L{end[0]} {end[1]}'
    part = dict(mode='land', start=origin, end=end, d=d, pieces=[dict(d=d)])
    geometry[ROAD] = {'from': a, 'to': b, 'mode': 'land', 'parts': [part]}
