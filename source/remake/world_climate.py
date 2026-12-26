"""Full-world climate, ten-day clock. Normals inform exposure, not historical event dates."""
from typing import NamedTuple

from .world_normals import NORMALS as MAIN_NORMALS
from . import india, silk_road, zhouhu

NORMALS = dict(MAIN_NORMALS, zhouhu=zhouhu.NORMALS, **india.NORMALS, **silk_road.NORMALS)

# Shared weather fronts are independent of political ownership. Precompute
# once per immutable climate edition, never per candidate, city view or turn.
_BASINS = {
    'amur': 'buyeo yilou east_xianbei',
    'korea': 'baekje mokji saro gaya dongye okjeo zhouhu',
    'kyushu': 'matsura ito na fumi iki tsushima',
    'seto': 'toma yamatai kuna',
    'selenga': 'selenga orkhon tuul kerulen',
    'gobi': 'danhan zhangbei khovd',
    'ili': 'wusun yueban',
    'tianshan': 'cheshi xiyu shanshan yanqi',
    'tarim': 'wucha shule yutian qiuci',
    'qinghai': 'huangzhong liangshao',
    'sutlej': 'zhangzhung',
    'murghab': 'merv',
    'lower_oxus': 'khwarazm',
    'zeravshan': 'sogd',
    'syr_darya': 'kangju dayuan',
    'bactria': 'dalverzin termez balkh emshi',
    'kabul': 'kabul kapisa nagara',
    'indus': 'purusa taxila',
    'yamuna': 'mathura saketa kausambi',
    'ganges': 'pataliputra campa tamralipti',
    'deccan': 'ujjain paithan vijayapuri',
    'lanka': 'madurai anuradhapura',
    'irrawaddy': 'pyu halin shan ksetra',
    'mekong': 'funan oceo jinlin',
    'champa': 'linyi',
    'malay': 'dunxun panpan langyaxiu',
    'sunda': 'sidiao yediao',
    'islands': 'luzon zhuya yizhou',
}
BASIN = {city: basin for basin, keys in _BASINS.items() for city in keys.split()}


class Month(NamedTuple):
    mean: float
    rain: int
    low: float
    wet: int
    flood: int
    deficit: int
    snow: int
    phase: str


def _month(t, rain, low, annual):
    # Per-thousand thresholds for the existing wet/deficit memory. A dry
    # oasis does not flood as often as a monsoon plain in its wettest month.
    wet = min(780, 35 + round(2.6 * rain))
    flood = min(45, 1 + rain // 7)
    deficit = min(360, max(45, 180 + round(6 * t) - 2 * rain))
    snow = 0 if low >= 3 or t >= 8 or not rain else min(74, round(min(1, (3-low)/6) * (10 + 1.4*rain)))
    if t <= 0:
        phase = 'freeze'
    elif rain >= max(45, min(120, annual / 10)):
        phase = 'wet'
    elif rain < min(60, max(18, annual / 22)):
        phase = 'dry'
    else:
        phase = 'normal'
    return Month(t, rain, low, wet, flood, deficit, snow, phase)


def _year(mean, prec, minimum):
    annual = sum(prec)
    return tuple(_month(t, mm, low, annual) for t, mm, low in zip(mean, prec, minimum, strict=True))


MONTHS = {key: _year(*values) for key, values in NORMALS.items()}

# Additional cyclone corridors and dust source areas. Frequencies are game
# weights. Keep the v19 Bengal, Kyushu, Kinki, Lanka and Champa tracks.
CYCLONES = (
    ('korea', 'gaya saro mokji baekje dongye zhouhu', {7:1,8:4,9:3}),
    ('gulf', 'oceo funan panpan langyaxiu', {10:1,11:2,12:1}),
)
DUST = {
    'tarim': (3,4,5,6), 'tianshan': (3,4,5), 'gobi': (3,4,5),
    'selenga': (3,4,5), 'ili': (3,4,5), 'bactria': (5,6,7,8,9),
    'indus': (4,5,6), 'yamuna': (4,5,6),
}


def exposure(city, month, fronts, draw, strike, previous, links, snowing):
    """Share one ten-day synoptic draw per basin, plus local variation."""
    basin = BASIN[city]
    profile = MONTHS[city][month-1]
    if basin not in fronts:
        fronts[basin] = (draw('front',basin), draw('snow-front',basin), draw('dust-front',basin))
    front, snowfall, dust = fronts[basin]
    if profile.snow and snowfall < profile.snow:
        snowing.add(city)
        # Only damaging snow enters the crop ledger, not every flurry.
        if draw('depth',city) < min(54, 9 + profile.rain//2):
            strike(city,'snow',1+draw('snow-level',city,limit=3))
    cold = profile.low < 7 and front < (12 if profile.low < 0 else 5)
    if cold and draw('cold',city) < 55:
        strike(city,'cold',1+draw('cold-level',basin,limit=3 if profile.low<0 else 2))
    if -3 <= profile.mean <= 15 and profile.low < 6:
        odds = 30 if cold else 4
        frost = draw('frost',city)
        if frost < odds + 9*previous.get('cold',0):
            strike(city,'frost',1+draw('frost-level',city,limit=3))
            if frost >= odds:
                links[city] = ['coldFrost']
    if 5 <= profile.mean <= 24 and profile.rain >= 15 and profile.low < 17:
        if draw('hail',city,limit=1000) < (20 if basin in ('qinghai','sutlej','kabul','ili') else 7):
            strike(city,'hail',1+draw('hail-level',city,limit=3))
    return dust < 12 and month in DUST.get(basin,()) and profile.rain < 55 and profile.mean > -4


def summaries(state, data):
    """Use committed precipitation and impact records. Never reroll in the UI."""
    latest = data['habitat'].get(str(state.turn),{})
    snowing = set(latest.get('snowing',()))
    wet = set(latest.get('wet',()))
    dry = set(latest.get('deficit',()))
    hits = data['history'][-1]['hits'] if data['history'] else {}
    result = {}
    for key in state.cities:
        if key not in MONTHS:
            continue
        p = MONTHS[key][state.month-1]
        local = hits.get(key,{})
        result[key] = dict(mean=p.mean, rain=p.rain, phase=p.phase, snow_chance=p.snow,
                           moisture='wet' if key in wet else 'dry' if key in dry else 'normal',
                           snow=local.get('snow',int(key in snowing)))
    return result
