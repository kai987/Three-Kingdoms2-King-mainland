"""Surveyed workings. A finite deposit belongs to the site, not the ruler."""
from . import grain_rotation
from functools import lru_cache

from .mineral_sites import SITES

# Batches, days and gold are scenario parameters. Saltworks sell finished salt;
# evaporation, boiling or crushing is included in their monthly operating cost.
SALTS = ('sea_salt', 'well_salt', 'rock_salt', 'lake_salt')
COST = dict(coal=3, gold_ore=14, silver_ore=10, copper_ore=6, iron_ore=4, tin_ore=7, lead_ore=5,
            sea_salt=7, well_salt=10, rock_salt=8, lake_salt=6)
PRICE = dict(coal=9, gold_ore=36, silver_ore=26, copper_ore=14, iron_ore=10, tin_ore=16, lead_ore=12,
             sea_salt=18, well_salt=23, rock_salt=21, lake_salt=17, bullion=54, silver=40,
             copper=26, tin=29, lead=23, bronze=72)
# Same supervisor, workshop slots, reserved output and clock as other crafts.
# Ordinary fuel is included. The optional coal charge replaces it for iron only.
COAL_IRON = dict(days=10, cost=1, items=dict(iron_ore=1, coal=1))
RECIPES = {
    'iron': (1, 20, 5, dict(iron_ore=1), 0),
    'copper': (1, 20, 6, dict(copper_ore=1), 0),
    'tin': (1, 20, 6, dict(tin_ore=1), 0),
    'lead': (1, 20, 5, dict(lead_ore=1), 0),
    'silver': (1, 30, 8, dict(silver_ore=1), 0),
    'bullion': (1, 30, 10, dict(gold_ore=1), 0),
    'bronze': (2, 30, 9, dict(copper=1, tin=1), 0),
}
BARTER = SALTS + ('bullion', 'silver', 'copper', 'bronze', 'lead', 'tin')
# Scenario assumptions, not dated claims of individual archaeological closures.
# Mature Han industrial districts affected by the wars require rehabilitation.
RUINED = frozenset("tie guxing wan pingyang jiang dongpingling ying linzi dongmou "
                   "zheng qiwest mianchi daling zhuo pei lujiang jinxiang handan liguo".split())
OLD = frozenset("bonan zhuti shuangbai yangshan qiongdu tanglang yuyuan bengu lvgao "
                "linqiong wuyang nanan dianchi buwei huiwu tonglushan shishi hanjia chan jiameng poyang pujiang".split())
# Setup gold, ten-day shifts, people per shift.
ENGINEERING = dict(ruined=(480, 12, 600), old=(320, 9, 400), prospect=(240, 6, 300),
                   salt=(120, 3, 150), expand=(240, 6, 300), salt_expand=(150, 3, 180))
MAX_LEVEL = 2
GRAIN = 10


# One shared reserve and one shift. The third lot replaces the primary
# output, even if a different owner worked the preceding two lots.
ASSOCIATED = dict(guiyang='lead_ore', yangshan='lead_ore', lvgao='silver_ore',
                  bengu='copper_ore', chan='silver_ore', jiameng='gold_ore')
PLACERS = frozenset(('hanjia', 'chan', 'jiameng', 'lishui', 'hanshui', 'bonan'))
# Costs belong to the working, including the sorting of associated ore.
SITE_COST = dict(hanjia=38, zhuti=28, huojing=6)


def wu_salt(state, city):
    return state.year >= 265 and state.cities[city].owner == 'wu'


def unit_cost(key, month, *, official=False):
    if key == 'nantou' and official:
        return 5
    cost = SITE_COST.get(key, COST[SITES[key][2]])
    return cost + (6 if key in PLACERS and 5 <= month <= 8 else 0)


@lru_cache(maxsize=1024)
def reference_costs(keys, high_water, official):
    """Local replacement costs for a configured export floor, not lot history."""
    prices = {}
    for key in keys:
        cost = unit_cost(key, 6 if high_water else 1, official=official)
        for good in {SITES[key][2], ASSOCIATED.get(key)} - {None}:
            prices[good] = max(prices.get(good, 0), cost)
    return prices


def product(key, extracted):
    if key in ASSOCIATED and extracted % 3 == 2:
        return ASSOCIATED[key]
    return SITES[key][2]


def pays_back(key, setup):
    """Optimistic test for automatic construction, ignoring labor and freight."""
    kind, cap = SITES[key][2], SITES[key][6]
    if not cap:
        return True
    second = cap // 3 if key in ASSOCIATED else 0
    value = (cap-second)*PRICE[kind] + second*PRICE[ASSOCIATED.get(key, kind)]
    return value - cap*unit_cost(key, 1) >= setup


def scheme(key, level):
    if SITES[key][2] in SALTS:
        return 'salt_expand' if level else 'salt'
    if level:
        return 'expand'
    return 'ruined' if key in RUINED else 'old' if key in OLD else 'prospect'


def project(key, level):
    gold, turns, people = ENGINEERING[scheme(key, level)]
    return dict(kind=scheme(key, level), gold=gold, turns=turns, workers=people, grain=(people + 19)//20)


def shift(key, row):
    if row.get('left'):
        return 'builders', project(key, row['level'])['workers']
    if SITES[key][2] in SALTS:
        return 'salt', 80 * row['level']
    return 'miners', 120 * row['level']


@lru_cache(maxsize=64)
def districts(roster):
    """Only two hosts change in this edition, on foundation of a new seat.
    A new roster invalidates this index. Never cache owners, stocks or reserves.
    """
    by_city = {}
    for key, (*_, epochs) in SITES.items():
        city = next((host for _, host in reversed(epochs) if host in roster), None)
        if city:
            by_city.setdefault(city, []).append(key)
    return {city: tuple(ids) for city, ids in by_city.items()}


# Migrate complete historical manifests only. A new save missing an arbitrary
# working must still fail validation. Never reset the progress of an old site.
SOUTH_SEAS = frozenset(('kwai', 'bongmieu', 'romchek', 'knongay', 'bangrin'))
HAN_BELTS = frozenset("shishi linhe chen gannan hanjia chan jiameng lishui poyang lingyang "
                       "hanshui wuan gongcoal yiyang kuchacoal kuchairon handan liguo pujiang "
                       "tieshan shazhong yanguan hailing quanzhou pingguo".split())


def migrate_sites(state):
    from .industry import pool
    p = pool(state)
    if not isinstance(p, dict) or p.get('stage') != 8:
        return
    rows = p.get('mining')
    if not isinstance(rows, dict):
        return
    hosts = districts(frozenset(state.cities))
    expected = {k for keys in hosts.values() for k in keys}
    previous = expected - HAN_BELTS
    if rows.keys() != previous and rows.keys() != previous - SOUTH_SEAS:
        return
    # The compact serializer preserves insertion order. Use the same city
    # grouping as new games and carry every existing entry through unchanged.
    p['mining'] = {
        key: rows[key] if key in rows else dict(city=city, level=0, extracted=0, running=False)
        for city, keys in hosts.items() for key in keys
    }


def reconcile(state, p):
    for city, keys in districts(frozenset(state.cities)).items():
        for key in keys:
            row = p['mining'].get(key)
            if not row:
                p['mining'][key] = dict(city=city, level=0, extracted=0, running=False)
            elif row['city'] != city or p['towns'][city]['owner'] != state.cities[city].owner:
                if 'deposit' in row:
                    from . import fiscal
                    grain_rotation.unload(state, 'mine:'+key, state.cities[row['city']], row.get('rations', 0))
                    fiscal.refund(state.cities[row['city']], row)
                row.update(city=city, running=False)


def validate(state, p, valid):
    from . import fiscal, grain_security
    from .industry import natural
    rows = p['mining']
    hosts = districts(frozenset(state.cities))
    valid(isinstance(rows, dict) and rows.keys() == {k for keys in hosts.values() for k in keys})
    for city, keys in hosts.items():
        for key in keys:
            r = rows[key]
            cap = SITES[key][6]
            valid(isinstance(r, dict) and r.keys() - {'left', 'deposit', 'rations'} == {'city', 'level', 'running', 'extracted'}
                  and r['city'] == city and natural(r['level'], 0, MAX_LEVEL)
                  and natural(r['extracted'], 0, cap or 10**9) and type(r['running']) is bool
                  and ('left' not in r or r['level'] < MAX_LEVEL
                       and natural(r['left'], 1, project(key, r['level'])['turns'])
                       and (not cap or r['extracted'] < cap))
                  and (r['level'] or (not r['extracted'] and (not r['running'] or 'left' in r)))
                  and (not r['running'] or (not cap or r['extracted'] < cap)
                       and state.cities[city].owner != 'neutral'))
            active = 'left' in r and r['running']
            if active and grain_security.enabled(state, 2):
                valid(type(r.get('rations')) is int and r['rations'] == project(key, r['level'])['grain'] * r['left'])
            else:
                valid('rations' not in r)
            if active or 'deposit' in r:
                workers = project(key, r['level'])['workers'] if active else 0
                valid(fiscal.valid_deposit(state, r, active, workers))


def reserve_works(state, city, row, spec, key):
    from . import fiscal, grain_security
    fiscal.deposit(state, city, row, spec['workers'])
    if grain_security.enabled(state, 2):
        row['rations'] = spec['grain'] * row['left']
        grain_rotation.load(state, 'mine:'+key, city, row['rations'])
        city.grain -= row['rations']


def operate(state, p, city, key, op, batch=None):
    from .industry import pay, require
    from . import fiscal
    from . import workforce
    require(p['stage'] >= 8 and isinstance(key, str) and key in p['mining'])
    row = p['mining'][key]
    cap = SITES[key][6]
    require(city.id == row['city'] and (not cap or row['extracted'] < cap))
    if op == 'develop_site':
        require(row['level'] < MAX_LEVEL and 'left' not in row)
        spec = project(key, row['level'])
        freed = shift(key, row)[1] if row['running'] else 0
        workforce.require(state, p, city.id, spec['workers'] - freed, batch)
        require(city.grain >= 500 + spec['grain'] and city.gold >= 100 + spec['gold'],
                '工程須保留百金、五百糧及首旬工糧。')
        fiscal.require_funding(state, city, spec)
        pay(state, city, p['towns'][city.id], spec['gold'])
        row.update(left=spec['turns'], running=True)
        reserve_works(state, city, row, spec, key)
    else:
        require((row['level'] or 'left' in row) and op == ('pause_site' if row['running'] else 'resume_site'))
        if not row['running']:
            if 'left' in row:
                fiscal.require_funding(state, city, project(key, row['level']), left=row['left'])
            workforce.require(state, p, city.id, shift(key, row)[1], batch)
            if 'left' in row:
                reserve_works(state, city, row, project(key, row['level']), key)
        else:
            grain_rotation.unload(state, 'mine:'+key, city, row.get('rations', 0))
            fiscal.refund(city, row)
        row['running'] = not row['running']


def progress(state, p, labor):
    """Advance after this turn's harvest. Newly completed sites start next turn."""
    from .industry import pay
    for city_id, record in labor.items():
        city = state.cities[city_id]
        if city.owner == 'neutral':
            continue
        for key, staffed in record['sites'].items():
            row = p['mining'][key]
            if not staffed or 'left' not in row:
                continue
            grain = project(key, row['level'])['grain']
            if 'rations' in row:
                if row['rations'] != grain * row['left']:
                    raise ValueError('Stale construction rations')
                grain_rotation.unpack(state, 'mine:'+key, grain)
                row['rations'] -= grain
                if not row['rations']:
                    del row['rations']
            else:
                if city.grain < 500 + grain:
                    continue
                pay(state, city, p['towns'][city_id], 0, grain, book=False)
            row['left'] -= 1
            if not row['left']:
                row.pop('left')
                row['level'] += 1


def production(state, p, hosts, holds, labor):
    """Plan from live warehouse room and the same city budget as settlement.
    Use stable site order even after a serializer has sorted the save keys.
    """
    from .industry import room
    for city_id, keys in hosts.items():
        city = state.cities[city_id]
        if city.owner == 'neutral':
            continue
        space = {}
        from . import fiscal
        keep_gold, keep_grain = fiscal.floors(state, city, 100, 500)
        gold, grain = max(0, city.gold - keep_gold), max(0, city.grain - keep_grain)
        for key in keys:
            row = p['mining'][key]
            if 'left' in row or not labor[city_id]['sites'].get(key):
                continue
            cap = SITES[key][6]
            cost = unit_cost(key, state.month, official=wu_salt(state, city_id))
            lots = {}
            for offset in range(row['level']):
                used = row['extracted'] + offset
                if (cap and used >= cap) or gold < cost or grain < GRAIN:
                    break
                good = product(key, used)
                if good not in space:
                    space[good] = room(p, city_id, good, holds)
                # Never skip over an unsold seam to get the next one.
                if space[good] <= 0:
                    break
                space[good] -= 1
                gold -= cost
                grain -= GRAIN
                lots[good] = lots.get(good, 0) + 1
            if lots:
                yield key, lots, cost


def extract(state, p, labor=None):
    """Called only from the once-per-turn industry tick on day 21."""
    from .industry import change, count, incoming, note, pay
    hosts = districts(frozenset(state.cities))
    if labor is None:
        from . import workforce
        batch = workforce.index(state, p)
        labor = {k: workforce.allocate(state, p, k, batch) for k in hosts}
    for key, lots, cost in production(state, p, hosts, incoming(p), labor):
        row = p['mining'][key]
        city = state.cities[row['city']]
        town = p['towns'][city.id]
        cap = SITES[key][6]
        total = sum(lots.values())
        pay(state, city, town, total * cost, total * GRAIN, book=False)
        for good, n in lots.items():
            change(town, good, n)
            count(town, 'produced', good, n)
            if 'city_revenue' in state.extension:
                from . import city_revenue
                city_revenue.produced(state,city.id,good,n)
            note(state, p, city.owner, city.id, 'extract', good, n)
        row['extracted'] += total
        if cap and row['extracted'] == cap:
            row['running'] = False


def view(state):
    if not state:
        return []
    from .industry import pool
    rows = (pool(state) or {}).get('mining', {})
    result = []
    for city, keys in districts(frozenset(state.cities)).items():
        for key in keys:
            zh, ja, kind, lon, lat, pin, cap, evidence, ref, _ = SITES[key]
            row = rows.get(key, {})
            level = row.get('level', 0)
            plan = project(key, level) if level < MAX_LEVEL else None
            result.append(dict(id=key, city=city, name=[zh, ja], kind=kind, lon=lon, lat=lat,
                               pin=list(pin), capacity=cap, evidence=evidence, source=ref,
                               remaining=cap-row.get('extracted', 0) if cap else None,
                               level=level, running=row.get('running', False),
                               next=plan['gold'] if plan and not row.get('left') else None,
                               project=plan, left=row.get('left', 0),
                               staff=shift(key, dict(level=max(1, level)))[1],
                               cost=unit_cost(key, state.month, official=wu_salt(state, city)), grain=GRAIN,
                               official=key == 'nantou' and wu_salt(state, city),
                               associated=ASSOCIATED.get(key), placer=key in PLACERS,
                               next_good=product(key, row.get('extracted', 0)),
                               high_water=key in PLACERS and 5 <= state.month <= 8))
    return result
