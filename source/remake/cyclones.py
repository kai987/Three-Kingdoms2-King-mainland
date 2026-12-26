"""One deterministic passage per hazard roll, separate from its map animation."""
from functools import lru_cache

from . import seismic_belts, world_climate

# The passage is shared with old disaster ledgers. Keep band and city order.
TRACKS = (
    ('strait', 'luzon yizhou', 'jianan kuaiji'),
    ('tonkin', 'luzon zhuya hepu jiaozhi jiuzhen rinan', 'yulin cangwu'),
    ('pearl', 'zhuya nanhai gaoliang hepu', 'cangwu shixing yulin'),
    ('zhejiang', 'yizhou jianan linhai kuaiji wujun', 'wuxing xindu danyang'),
    ('jiangsu', 'wujun guangling donghai langya', 'xiapi danyang jiujiang'),
    ('yellow', 'donglai beihai liaodong lelang daifang', 'qi xuantu liaoxi'),
)
OVERSEAS = (
    ('kyushu', 'matsura ito na fumi iki tsushima', {6:1,7:3,8:6,9:6,10:2}),
    ('kinki', 'toma yamatai kuna', {7:2,8:4,9:5,10:2}),
    ('bengal', 'tamralipti ksetra', {4:1,5:3,10:4,11:4}),
    ('lanka', 'madurai anuradhapura', {5:1,10:2,11:3,12:2}),
    ('champa', 'linyi', {8:2,9:4,10:6,11:4}),
)
# Longitudes and latitudes. Two offshore fixes, a coastal impact and a
# weakening inland remnant. The ten-day clock is a narrative time scale.
PATH = {
    'strait': ((129,16),(125,20),(121.35,23.8),(120.9,24.15),(120.6,24.4)),
    'tonkin': ((115,15),(110,17),(106.4,20.6),(104.9,21.4),(103.9,21.9)),
    'pearl': ((118,16),(115,19.6),(113,22.45),(111.6,23.6),(110.6,24)),
    'zhejiang': ((130,22),(125,26.5),(121.4,28.55),(119.6,29.7),(118.35,30.2)),
    'jiangsu': ((129,28),(124.7,31),(120.35,32.6),(119.1,33.8),(118.3,34.2)),
    'yellow': ((124,29),(123.5,34),(121,37),(119.8,37.1),(119,37.1)),
    'kyushu': ((131.5,25),(128.4,30),(129.98,33.3),(130.5,33.3),(130.9,33.35)),
    'kinki': ((139,25),(136,30),(135.7,33.95),(135.85,34.85),(136.2,35.55)),
    'bengal': ((89,13),(89.7,18),(88.25,22.2),(87.7,23.5),(87.8,24.6)),
    'lanka': ((87,7),(83,8.6),(80.9,8.2),(80.5,8.35),(80.05,8.45)),
    'champa': ((115,13),(111.5,15),(108.15,15.9),(106.65,16.7),(105.35,17.2)),
    'korea': ((128,26),(126.9,31.3),(128.6,35.15),(128.55,36.32),(128.8,37.4)),
    'gulf': ((109,6),(106,8),(105.1,9.95),(104.6,11.2),(103.6,12.1)),
}
SCALE = (.43, .8, 1, .75, .48)
OPACITY = (.35, .68, .86, .5, .21)


@lru_cache(maxsize=128)
def schedule(roll, seed, turn, month, regional, local):
    """Immutable rolls only. Never cache mutable city sets, owners or damage."""
    def draw(*keys, limit=100):
        return roll(seed, turn, *keys, limit=limit)

    storms = []
    if draw('storm') < {5:3,6:8,7:19,8:26,9:23,10:13,11:4}.get(month,0):
        choices = (0,1,1,2,2,3,3,4,5) if 7 <= month <= 9 else (0,0,1,1,2,3)
        basin, coast, inland = TRACKS[choices[draw('track',limit=len(choices))]]
        strength = 1+draw('storm-level',limit=3)
        storms.append((basin, strength, coast, inland))
    if regional:
        for basin, coast, months in OVERSEAS + (world_climate.CYCLONES if local else ()):
            if month in months and draw('cyclone', basin) < months[month]:
                storms.append((basin, 1+draw('cyclone-level', basin, limit=3), coast, ''))
    return tuple(storms)


def passages(state, roll, turn, month, active):
    for basin, strength, coast, inland in schedule(
            roll, state.seed, turn, month, seismic_belts.world_enabled(state), seismic_belts.local_climate(state)):
        targets = {k:strength for k in coast.split() if k in active}
        if strength > 1:
            targets.update((k,strength-1) for k in inland.split() if k in active)
        if targets:
            yield basin, strength, targets


def _chart(catalog, state, history, roll):
    """Only show tracks with a real city strike, including two warning turns."""
    from .road_disasters import date_at

    past = {r['turn']:r['hits'] for r in history}
    forecast = {}
    result = []
    for stage in range(5):
        hit_turn = state.turn+2-stage
        if hit_turn < 1:
            break
        year, month, _ = date_at(state,hit_turn)
        if hit_turn > state.turn:
            if (year,month) not in forecast:
                forecast[year,month] = set(catalog.active_city_ids(year,month))
            active = forecast[year,month]
        else:
            # The ledger, not current ownership or a previous camera, decides
            # which storms actually made landfall in this campaign.
            active = {k for k,v in past.get(hit_turn,{}).items() if v.get('typhoon')}
            if not active:
                continue
        for basin, strength, targets in passages(state,roll,hit_turn,month,active):
            result.append(dict(id=f'{state.seed}-{hit_turn}-{basin}', stage=stage,
                               center=PATH[basin][stage], affected=len(targets),
                               diameter_km=round((340+strength*140)*SCALE[stage]),
                               opacity=OPACITY[stage]))
    return result


def _key(state):
    return state.seed, state.turn, state.year, state.month, state.day, state.extension['road_disasters']['version']


def prepare(game, state, history, roll):
    # Outside save content. Each campaign belongs to one immutable catalog.
    # Keep the previous chart too in case a tentative turn is rolled back.
    charts = getattr(game, '_storm_charts', {})
    charts[_key(state)] = _chart(game.catalog, state, history, roll)
    if len(charts) > 2:
        del charts[next(iter(charts))]
    game._storm_charts = charts


def view(game, state):
    return [dict(row) for row in getattr(game, '_storm_charts', {}).get(_key(state), ())]
