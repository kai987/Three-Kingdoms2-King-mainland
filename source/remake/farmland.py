"""District land use. Physical areas in km², livestock food in ration equivalents."""
from functools import lru_cache
from typing import NamedTuple
from . import economy_rules, grain_units, irrigation, public_works

YIELD_DIVISOR = 31_000_000

# Model weights for occupational mix, NOT a census or modern vegetation map.
# The district keeps its economy across a conquest. See the verification ledger.
GRAZING = {
    **dict.fromkeys('danhan east_xianbei zhangbei kerulen tuul orkhon selenga khovd '
                    'yueban wusun liangshao zhangzhung'.split(), 100),
    **dict.fromkeys('shangjun liucheng huangzhong xihai kangju shanshan'.split(), 65),
    **dict.fromkeys('xihe wuyuan yunzhong shuofang dingxiang dai xiping wucha'.split(), 45),
    **dict.fromkeys('liaoxi youbeiping yanmen shanggu beidi longxi jincheng wuwei zhangye '
                    'jiuquan dunhuang cheshi buyeo zhouhu wudu yinping yuexi yunnan yongchang'.split(), 25),
}


class District(NamedTuple):
    surface: int
    capacity: int
    soil: int
    forage: int
    farm: int
    pasture: int
    share: int
    extra: int = 0

    def split(self, total):
        # Ten times as much range as farmland per worker. Respect both local
        # ceilings, putting remaining development into the available sector.
        # New irrigable land is exclusively cropland. Do not reclassify
        # established pastures or work dormant acreage during disrepair.
        total = min(total, self.capacity)
        if self.extra:
            original = self.capacity-self.extra
            if total >= original:
                return total-self.pasture, self.pasture
        grazing = round(total * 10*self.share / (100+9*self.share))
        grazing = max(total-self.farm+self.extra, min(self.pasture, grazing))
        return total-grazing, grazing


@lru_cache(maxsize=8192)
def _district(edition, key):
    from .terrain_tables import DATED, FIELDS
    surface, farm, soil, pasture, forage = DATED.get(edition, {}).get(key) or FIELDS[key]
    share = GRAZING.get(key, 0)
    farm = (farm*(100-share)+99)//100
    pasture = min(surface-farm, (pasture*share+99)//100)
    return District(surface, farm+pasture, soil, forage, farm, pasture, share)


@lru_cache(maxsize=128)
def _split(edition, seat):
    from .diannong_data import AREAS, HOSTS, SHAPES
    shape = SHAPES[edition][seat]
    host = HOSTS[shape]
    base = _district(edition, host)
    area = AREAS[shape][0]
    farm = base.farm * area // base.surface
    child = base._replace(surface=area, capacity=farm, farm=farm)
    rest = base._replace(surface=base.surface-area, capacity=base.capacity-farm, farm=base.farm-farm)
    return host, rest, child


def base_district(game, key, state=None):
    data = game.catalog.data
    edition = data['start_year']*100 + data['start_month']
    if data.get('diannong_seats') and key in ('piling','xiangcheng','yingchuan','wujun','danyang','wuxing'):
        seat = 'xiangcheng' if key in ('xiangcheng','yingchuan') else 'piling'
        host, rest, child = _split(edition, seat)
        if key == seat:
            return child
        if state is None:
            state = getattr(game, 'state', None)
        if key == host and seat in (state.cities if state else data['active_cities']):
            return rest
    return _district(edition, key)


def district(game, key, state=None, *, ceiling=False):
    base = base_district(game, key, state)
    pct = irrigation.bonus(state, key, 'area', ceiling=ceiling)
    if not pct:
        return base
    data = game.catalog.data
    # A later administrative split transfers surveyed holdings, not the
    # headworks. Keep its original improved area with the host.
    original = _district(data['start_year']*100 + data['start_month'], key)
    extra = min(base.surface-base.capacity, (original.farm*pct+50)//100)
    return base._replace(capacity=base.capacity+extra, farm=base.farm+extra, extra=extra)


def transfer(game, rows, key, child):
    """Repartition only surveyed farmland. A political parent may differ from the GIS host."""
    data = game.catalog.data
    host, rest, part = _split(data['start_year']*100 + data['start_month'], key)
    row = rows[host]
    child['cropland'] = min(part.capacity, row['cropland'] * part.capacity // (rest.capacity + part.capacity))
    row['cropland'] -= child['cropland']
    child['land'] = row['land']


def limit(game, key):
    d = district(game, key)
    return min(999, 180 + (d.soil*(100-d.share) + d.forage*d.share)//100)


def initialize(game, key, row, state=None):
    d = district(game, key, state)
    target = (row['population']*(100+9*d.share)+5999)//6000
    row['cropland'] = min(d.capacity, max(1, target))
    row['land'] = min(row['land'], limit(game, key))


def reclamation(game, key, row, steps, state=None):
    d = district(game, key, state)
    if state and irrigation.pending(state, key):
        return 0
    # Only an order beginning on the new frontier may hire a clearance
    # crew. Finish the original fields at their unchanged rate first.
    base = d.capacity-d.extra
    cap = base if row['cropland'] < base else d.capacity
    if row['cropland'] >= base and cap > base and not public_works.quota(state, key):
        return 0
    return max(0, min(cap-row['cropland'], steps*max(1,(base+499)//500)))


def clearance(game, state, key, row):
    return row['cropland'] >= base_district(game, key, state).capacity


def queue(state, key, area):
    from .strategy import KEY
    pool = state.extension[KEY].setdefault(irrigation.PENDING, {})
    pool[key] = dict(area=area, left=area*irrigation.LABOR)


def natural(game, state, key):
    from . import agriculture
    base = agriculture.natural(game.catalog, key)
    if not state.extension.get('farmland') or key not in GRAZING:
        return base
    d = district(game, key)
    return (base*(100-d.share) + (800+d.forage//3)*d.share)//100


def season(month):
    return 75 if month in (12,1,2) else 120 if month in (6,7,8) else 100


def _worked(d, area, workers):
    fields, pasture = d.split(area)
    # Use the same households only once. One pasture km² needs 3.5 people.
    need = 35*(fields*10+pasture)
    labor = min(need, max(0,workers)*10)
    if labor == need:
        return fields, pasture
    return fields*labor//need, pasture*labor//need


def _rate(d, grade, month, irrigation):
    factor = 1000+grade//2
    return (200+d.soil)*factor*(100+irrigation)//100, (200+d.forage)*factor*season(month)//1000


def potential(game, key, row, town, workers, *, month=4, maximum=False, state=None):
    """Physical output before governance, crop sharing, damage and climate."""
    d = district(game, key, state)
    fields, pasture = (d.farm, d.pasture) if maximum else _worked(d,row['cropland'],workers)
    crop, stock = _rate(d, limit(game,key) if maximum else row['land'], month, public_works.crop_bonus(state, key))
    output = fields*crop + pasture*stock
    return output*(100+economy_rules.TOWN_AGRICULTURE[town].grain_bonus_percent)//YIELD_DIVISOR


def support(grain, town):
    percent = economy_rules.TOWN_AGRICULTURE[town].resident_rate_percent if grain_units.current_rations() else 1
    return max(0,grain)*100*grain_units.denominator()//(30*percent)


def details(game, state, key, row, town, workers):
    d = district(game,key,state)
    fields, pasture = d.split(row['cropland'])
    crops, grazed = _worked(d,row['cropland'],workers)
    crop, stock = _rate(d, row['land'], state.month, public_works.crop_bonus(state, key))
    base = natural(game,state,key)
    peak = potential(game,key,row,town,0,month=state.month,maximum=True,state=state)
    scale = 2 if grain_units.current_rations() else 1
    peak = (peak*scale*base+500)//1000
    per_unit = scale*base/(10*YIELD_DIVISOR)
    task = irrigation.pending(state, key) if state else None
    return dict(area=row['cropland'],improved=d.extra, dormant=max(0,row['cropland']-d.capacity),
                clearing=task['area'] if task else 0, remaining=task['left'] if task else 0,
                irrigation=public_works.crop_bonus(state, key), limit=d.capacity,district=d.surface,soil=d.soil,
                system='pasture' if d.share==100 else 'mixed' if d.share else 'farm',
                farm=fields, farm_cap=d.farm, pasture=pasture, pasture_cap=d.pasture,
                pasture_season=season(state.month), forage=d.forage, crop_worked=crops, grazed=grazed,
                required_workers=(35*(10*fields+pasture)+9)//10,
                worked=crops+grazed, grade_limit=limit(game,key),
                peak=peak,peak_population=support(peak,town),
                yield_per_km2=round(crop*per_unit,3), pastoral_yield=round(stock*per_unit,3))
