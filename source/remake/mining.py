"""Surveyed workings. A finite deposit belongs to the site, not the ruler."""
from functools import lru_cache

from .mineral_sites import SITES

# Batches, days and gold are scenario parameters. Saltworks sell finished salt;
# evaporation, boiling or crushing is included in their monthly operating cost.
SALTS = ('sea_salt', 'well_salt', 'rock_salt', 'lake_salt')
COST = dict(gold_ore=14, silver_ore=10, copper_ore=6, iron_ore=4, tin_ore=7, lead_ore=5,
            sea_salt=7, well_salt=10, rock_salt=8, lake_salt=6)
PRICE = dict(gold_ore=36, silver_ore=26, copper_ore=14, iron_ore=10, tin_ore=16, lead_ore=12,
             sea_salt=18, well_salt=23, rock_salt=21, lake_salt=17, bullion=54, silver=40,
             copper=26, tin=29, lead=23, bronze=72)
# Same supervisor, workshop slots, reserved output and clock as other crafts.
# Fuel is included in the price of firing the furnace.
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
BUILD = (60, 120)
GRAIN = 10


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


def reconcile(state, p):
    for city, keys in districts(frozenset(state.cities)).items():
        for key in keys:
            row = p['mining'].get(key)
            if not row:
                p['mining'][key] = dict(city=city, level=0, extracted=0, running=False)
            elif row['city'] != city or p['towns'][city]['owner'] != state.cities[city].owner:
                row.update(city=city, running=False)


def validate(state, p, valid):
    from .industry import natural
    rows = p['mining']
    hosts = districts(frozenset(state.cities))
    valid(isinstance(rows, dict) and rows.keys() == {k for keys in hosts.values() for k in keys})
    for city, keys in hosts.items():
        for key in keys:
            r = rows[key]
            cap = SITES[key][6]
            valid(isinstance(r, dict) and r.keys() == {'city', 'level', 'running', 'extracted'}
                  and r['city'] == city and natural(r['level'], 0, len(BUILD))
                  and natural(r['extracted'], 0, cap or 10**9) and type(r['running']) is bool
                  and (r['level'] or not (r['running'] or r['extracted']))
                  and (not r['running'] or (not cap or r['extracted'] < cap)
                       and state.cities[city].owner != 'neutral'))


def operate(state, p, city, key, op):
    from .industry import pay, require
    require(p['stage'] >= 8 and isinstance(key, str) and key in p['mining'])
    row = p['mining'][key]
    cap = SITES[key][6]
    require(city.id == row['city'] and (not cap or row['extracted'] < cap))
    if op == 'develop_site':
        require(row['level'] < len(BUILD))
        pay(state, city, p['towns'][city.id], BUILD[row['level']])
        row['level'] += 1
        row['running'] = True
    else:
        require(row['level'] and op == ('pause_site' if row['running'] else 'resume_site'))
        row['running'] = not row['running']


def production(state, p, hosts, holds):
    """Plan from live warehouse room and the same city budget as settlement.
    Use stable site order even after a serializer has sorted the save keys.
    """
    from .industry import room
    for city_id, keys in hosts.items():
        city = state.cities[city_id]
        if city.owner == 'neutral':
            continue
        space = {}
        gold, grain = max(0, city.gold - 100), max(0, city.grain - 500)
        for key in keys:
            row = p['mining'][key]
            if not row['running']:
                continue
            good, cap = SITES[key][2], SITES[key][6]
            if good not in space:
                space[good] = room(p, city_id, good, holds)
            n = min(row['level'], cap - row['extracted'] if cap else row['level'],
                    space[good], gold // COST[good], grain // GRAIN)
            if n > 0:
                space[good] -= n
                gold -= COST[good] * n
                grain -= GRAIN * n
                yield key, n


def extract(state, p):
    """Called only from the once-per-turn industry tick on day 21."""
    from .industry import change, count, incoming, note, pay
    hosts = districts(frozenset(state.cities))
    for key, n in production(state, p, hosts, incoming(p)):
        row = p['mining'][key]
        city = state.cities[row['city']]
        town = p['towns'][city.id]
        good, cap = SITES[key][2], SITES[key][6]
        pay(state, city, town, n * COST[good], n * GRAIN, book=False)
        change(town, good, n)
        count(town, 'produced', good, n)
        row['extracted'] += n
        if cap and row['extracted'] == cap:
            row['running'] = False
        note(state, p, city.owner, city.id, 'extract', good, n)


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
            result.append(dict(id=key, city=city, name=[zh, ja], kind=kind, lon=lon, lat=lat,
                               pin=list(pin), capacity=cap, evidence=evidence, source=ref,
                               remaining=cap-row.get('extracted', 0) if cap else None,
                               level=level, running=row.get('running', False),
                               next=BUILD[level] if level < len(BUILD) else None,
                               cost=COST[kind], grain=GRAIN))
    return result
