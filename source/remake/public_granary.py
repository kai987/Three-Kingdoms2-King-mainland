"""Physical city grain storage. The strategic granary is a claim on this stock.

Version 2 adds disaster resilience to the optional new-campaign rule. Capacity, headquarters and room are
derived from the live campaign, never accepted as inputs to a building order.
"""
from . import grain_rotation
from . import city_economy, seismic_recovery
from .errors import GameError

FIELD = 'public_granary_version'
POOL = 'public_granary'
LIMIT = 100_000_000
# Display grain units, ordered by city size and current town development.
BASE = (80_000, 100_000, 120_000, 140_000, 170_000, 220_000, 240_000, 280_000, 320_000)
COST = (400, 800, 1_200)
BONUS = 25
HQ = 50


def enabled(state):
    return POOL in getattr(state, 'extension', {})


def headquarters(game, state, *, owner=None):
    """Check a known seat live. Resolve displaced seats using the full ledger."""
    if not enabled(state) or owner == 'neutral':
        return {}
    if owner is not None:
        key = game.catalog.factions.get(owner, {}).get('city')
        if key in state.cities and state.cities[key].owner == owner:
            return {owner: key}
    seats = {owner: row['city'] for owner, row in game.catalog.factions.items()
             if row.get('city') in state.cities and state.cities[row['city']].owner == owner
             and owner != 'neutral'}
    fallback = {}
    for key, city in state.cities.items():
        owner = city.owner
        if owner == 'neutral' or owner in seats:
            continue
        if state.extension['leaders'].get(owner) in city.roster.officer_ids:
            seats[owner] = key
            continue
        rank = city_economy.TIER_MULTIPLIERS[city_economy.tier_at(
            game.catalog.data, key, state.year, state.month)]
        fallback[owner] = min(fallback.get(owner, (0, '')), (-rank, key))
    for owner, (_, key) in fallback.items():
        seats.setdefault(owner, key)
    return seats


def owner_seat(game, state, owner):
    """Single-realm forecast. Check ownership live, including after annexations."""
    return headquarters(game, state, owner=owner)


def _base(game, state, city, seats, town):
    if seats is None:
        authored = game.catalog.factions.get(city.owner, {}).get('city')
        if city.owner == 'neutral' or authored in state.cities and state.cities[authored].owner == city.owner:
            hq = city.owner != 'neutral' and authored == city.id
        else:
            hq = headquarters(game, state).get(city.owner) == city.id
    else:
        hq = seats.get(city.owner) == city.id
    tier = city_economy.tier_at(game.catalog.data, city.id, state.year, state.month)
    town = town or city_economy.town_level(game, state, city.id)
    grade = (city_economy.TIER_MULTIPLIERS[tier]-1)*3 + town
    return grade, hq


def _capacity(grade, hq, level):
    return BASE[grade-1]*(100 + HQ*int(hq) + BONUS*level)//100


def _nominal(state, key, grade, hq, level):
    size = _capacity(grade, hq, level)
    if key in ('wei', 'hanzhong') and state.extension.get('strategy_council', {}).get('public_works'):
        from . import public_works
        size += size * public_works.benefit(state, key, 'store') // 100
    return size


def capacity(game, state, city, seats=None, *, town=None):
    if not enabled(state):
        return LIMIT
    grade, hq = _base(game, state, city, seats, town)
    return _usable(state, city.id, _nominal(state, city.id, grade, hq, state.extension[POOL]['levels'].get(city.id, 0)))


def _usable(state, key, nominal):
    pool = state.extension[POOL]
    durability = pool.get('safety', {}).get(key, {}).get('durability', 100)
    return nominal * (100 - seismic_recovery.penalty(state, key)) * durability // 10000


def room(game, state, city, seats=None):
    return max(0, capacity(game, state, city, seats) - city.grain)


def projected(stock, incoming, limit):
    # The existing excess is usable. Only new receipts need room.
    return min(max(stock, limit), stock + incoming)


def credit_crop(game, state, city, amount, seats):
    """Monthly production, appointed-officer bonus and autumn harvest only."""
    accepted = min(amount, room(game, state, city, seats))
    if accepted < amount and enabled(state):
        missed = state.extension[POOL]['uncollected']
        missed[city.id] = missed.get(city.id, 0) + amount-accepted
    grain_rotation.crop(state, city, accepted)
    city.grain += accepted
    return accepted


def quote(game, state, city, seats=None):
    grade, hq = _base(game, state, city, seats, None)
    pool = state.extension[POOL]
    level = pool['levels'].get(city.id, 0)
    nominal = _nominal(state, city.id, grade, hq, level)
    limit = _usable(state, city.id, nominal)
    full = level == len(COST)
    result = dict(grade=grade, base=BASE[grade-1], headquarters=hq, bonus=HQ if hq else 0,
                level=level, max_level=len(COST), capacity=limit, free=max(0, limit-city.grain),
                over=max(0, city.grain-limit), uncollected=pool['uncollected'].get(city.id, 0),
                next_capacity=None if full else _usable(state, city.id, _nominal(state, city.id, grade, hq, level+1)),
                gold=None if full else COST[level])
    if limit < nominal:
        result['undamaged_capacity'] = nominal
    return result


def configure(game, state, version):
    if type(version) is not int or version not in (0, 1, 2):
        raise GameError('官倉容量規則版本無效。')
    if not version:
        return
    state.extension[POOL] = dict(version=version, levels={}, uncollected={}, carry={})
    if version == 2:
        state.extension[POOL].update(safety={}, ai_turn=0)
    seats = headquarters(game, state)
    for key, city in state.cities.items():
        grade, hq = _base(game, state, city, seats, None)
        # Preserve authored exceptional opening stores with the smallest
        # prebuilt annex that fits. Never spend a starting order or move food.
        level = 0
        while level < len(COST) and city.grain > _capacity(grade, hq, level):
            level += 1
        if level:
            state.extension[POOL]['levels'][key] = level


def reconcile(game, state):
    """Tag existing excess after a capital change, size change or quake.

    No new deposits until stock drops below the live limit. Consumption and
    sales draw from the same physical grain, with no parallel reserve.
    """
    if not enabled(state):
        return
    seats = headquarters(game, state)
    grain_rotation.reconcile(state)
    state.extension[POOL]['carry'] = {key: city.grain for key, city in state.cities.items()
                                      if city.grain > capacity(game, state, city, seats)}


def validate(game, state):
    if not enabled(state):
        return
    pool = state.extension[POOL]
    if type(pool) is not dict or type(pool.get('version')) is not int or pool['version'] not in (1, 2):
        raise ValueError('Public granary version')
    fields = {'version', 'levels', 'uncollected', 'carry'}
    if pool['version'] == 2:
        if 'rotation' in pool:
            fields.add('rotation')
            grain_rotation.validate(state, game)
        fields.update(('safety', 'ai_turn'))
    if set(pool) != fields:
        raise ValueError('Public granary fields')
    if pool['version'] == 2:
        from . import granary_safety
        granary_safety.validate(state, pool)
    for field, maximum in (('levels', len(COST)), ('uncollected', 2**53-1), ('carry', LIMIT)):
        values = pool[field]
        if type(values) is not dict or any(key not in state.cities or type(value) is not int
                                           or not 1 <= value <= maximum for key, value in values.items()):
            raise ValueError('Public granary '+field)
    seats = headquarters(game, state)
    for key, city in state.cities.items():
        limit = capacity(game, state, city, seats)
        ceiling = _nominal(state, key, 9, True, pool['levels'].get(key, 0))
        if city.grain > ceiling and state.extension.get('fiscal_balance') == 4:
            # Even the largest HQ can get a return after filling its warehouse.
            # Only paused, unfinished works can account for that temporary excess.
            # The normal receiving capacity stays unchanged.
            from . import fiscal
            ceiling += fiscal.paused_rations(state, city)
        if (pool['carry'].get(key) != (city.grain if city.grain > limit else None)
                or city.grain > ceiling):
            raise ValueError('Invalid public grain stock')
