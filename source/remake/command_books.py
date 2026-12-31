"""Faction-wide strategic orders; views never grant or consume an order.

The original owned-city table comes from ROM bank25 $A0E4 (file0x320F4).
The remake starts scaling at four cities and refreshes every ten days.
"""
from collections import Counter

from .errors import GameError

VIEW_SCHEMA = LEGACY_SCHEMA = 'tk2-command-books-v1'
PREVIOUS_SCHEMA = 'tk2-command-books-v2'
SCHEMA = 'tk2-command-books-v3'
TOTAL_BY_CITIES = (0, 3, 3, 3, 4, 5, 7, 7, 7, 8, 8, 8, 8, 9, 9, 9,
                   9, 10, 10, 10, 11, 11, 11, 11, 12, 12, 12, 12, 13, 13, 13)
PREVIOUS_GROWTH_START = 28
GROWTH_START = 4
CAP_CITIES = 42
MAXIMUM = 40
CITY_DEPARTURES = 9
COSTS = dict(strategy=1, recruit=1, recruit_officer=1, persuade_officer=1, staff_recruit=1,
             hire_staff=1, refresh_staff=1, manage_staff=0, rehire_staff=1, dismiss_staff=0, depart=1, transfer=1, dispatch_transport=1, diplomacy=1,
             search_treasure=1, reward_officer=1, sell_treasure=1,
             develop_land=1, develop_industry=1, develop_population=1, organize_city=1,
             develop_town=1, expand_granary=1, rebuild_city=1, relieve_city=1, epidemic_response=1, treat_officer=1, study_officer=1, trade_grain=1,
             buy_equipment=1, improve_prevention=1, equip_owned=1,
             allocate=1, resupply_march=1, transport_treasure=1,
             set_domestic=0, set_logistics=0, set_governor=0,
             set_treasury_policy=0, set_facility_policy=0, reject_staff=0,
             choose_successor=0, allocation_close=0)


def total(cities, *, schema=SCHEMA):
    if type(cities) is not int or not 0 <= cities <= 512:
        raise ValueError('Invalid command-book city count')
    if schema == LEGACY_SCHEMA:
        return TOTAL_BY_CITIES[min(cities, len(TOTAL_BY_CITIES) - 1)]

    previous = schema == PREVIOUS_SCHEMA
    start = PREVIOUS_GROWTH_START if previous else GROWTH_START
    if cities <= start:
        return TOTAL_BY_CITIES[cities]
    base = TOTAL_BY_CITIES[start]
    city_span = CAP_CITIES - start
    extra_cities = min(cities, CAP_CITIES) - start
    rounding = 0 if previous else city_span // 2
    return base + ((MAXIMUM - base) * extra_cities + rounding) // city_span


def cost(kind):
    if type(kind) is int and 0 <= kind <= MAXIMUM:
        return kind
    if type(kind) is str and kind in COSTS:
        return COSTS[kind]
    raise ValueError('Unknown strategic order cost')


def _grant(state, city_ids, schema):
    from .epidemic_effects import court_closed
    closed = 'henan' in city_ids and court_closed(state)
    return total(len(city_ids), schema=schema) - int(closed)


def initialize(game, state, *, legacy=False):
    """Opening/turn reset only; one conservative import for current old saves."""
    schema = LEGACY_SCHEMA if legacy else SCHEMA
    factions = {}
    by_owner = {}
    for city in state.cities.values():
        by_owner.setdefault(city.owner, []).append(city)
    for owner in sorted(game.catalog.factions):
        if owner == 'neutral':
            continue
        holdings = by_owner.get(owner, ())
        city_ids = sorted(c.id for c in holdings)
        grant = _grant(state, city_ids, schema)
        used = min(grant, sum(c.action_used for c in holdings)) if legacy else 0
        factions[owner] = dict(city_count=len(holdings), city_ids=city_ids, total=grant,
                               legacy_used=used, used=used, orders=[])
    state.extension['command_books'] = dict(
        schema=schema, turn=state.turn, factions=factions)


def unspent(state, owner):
    row = state.extension.get('command_books', {}).get('factions', {}).get(owner)
    if row is None or owner in state.extension.get('ended_factions', []):
        return 0
    return max(0, row['total'] - row['used'])


def remaining(state, owner):
    available = unspent(state, owner)
    if (available and state.extension.get('transport_infrastructure_rules_version') == 308
            and owner != state.player and state.extension.get('transport_infrastructure', {}).get('jobs')):
        from . import transport_infrastructure
        return max(0, available - transport_infrastructure.outstanding_books(state, owner))
    return available


def can_spend(state, owner, kind=1):
    amount = cost(kind)
    if owner == 'neutral':
        return False
    # unspent already rejects missing or finished factions. For a zero-cost
    # action distinguish these from a live faction with an empty ledger.
    if not amount:
        return (owner in state.extension.get('command_books', {}).get('factions', {})
                and owner not in state.extension.get('ended_factions', []))
    return remaining(state, owner) >= amount


def require(state, owner, kind=1):
    if not can_spend(state, owner, kind):
        raise GameError('本勢力命令書不足。')


def _departures(state):
    return (receipt['city'] for row in state.extension['command_books']['factions'].values()
            for receipt in row['orders'] if receipt['kind'] == 'depart')


def can_depart(state, city):
    return sum(key == city for key in _departures(state)) < CITY_DEPARTURES


def spend(state, city, kind, *, wharf_continuation=False):
    """Shared service commit point, called once per accepted strategic order."""
    if type(kind) is not str or kind not in COSTS:
        raise ValueError('Unknown strategic order receipt kind')
    amount = cost(kind)
    if wharf_continuation:
        if kind != 'dispatch_transport' or unspent(state, city.owner) < amount:
            raise GameError('本勢力命令書不足。')
    else:
        require(state, city.owner, amount)
    if amount:
        row = state.extension['command_books']['factions'][city.owner]
        close_allocation(state, city.owner)
        row['used'] += amount
        row['orders'].append(dict(city=city.id, kind=kind, cost=amount))
        # Retained as a historical activity marker, never as an eligibility lock.
        city.action_used = True
    return amount


def active_allocation(state, owner, city=None):
    """The current paid city-wide distribution, never a client-created credit."""
    row = state.extension['command_books']['factions'].get(owner, {})
    active = row.get('allocation', {}).get('active')
    if active is None or city is not None and active['city'] != city:
        return None
    receipt = row['orders'][active['receipt']]
    return dict(id=active['id'], city=active['city'], source=receipt['kind'])


def open_allocation(state, city):
    """Attach a flow only to the just-paid recruit/allocation receipt.

    Optional ledger metadata preserves the exact representation of existing
    current-format saves that have never used the city-wide interface.
    """
    row = state.extension['command_books']['factions'][city.owner]
    receipt = row['orders'][-1]
    if receipt['city'] != city.id or receipt['kind'] not in ('allocate', 'recruit'):
        raise ValueError('Allocation flow requires a paid city recruitment/allocation receipt')
    allocation = row.setdefault('allocation', dict(serial=0, active=None))
    serial = allocation['serial'] + 1
    identity = f'{state.turn}:{city.owner}:{city.id}:{serial}'
    receipt['allocation_flow'] = identity
    allocation.update(serial=serial, active=dict(id=identity, city=city.id, receipt=len(row['orders']) - 1))
    return identity


def require_allocation(state, city, identity):
    active = active_allocation(state, city.owner, city.id)
    if not isinstance(identity, str) or active is None or identity != active['id']:
        raise GameError('配兵流程已結束，請重新開啟編兵。')


def close_allocation(state, owner, *, city=None, identity=None):
    """An old dialog's close callback cannot close a newer distribution."""
    row = state.extension['command_books']['factions'].get(owner, {})
    allocation = row.get('allocation')
    active = allocation.get('active') if allocation else None
    if active is None or city is not None and active['city'] != city or identity is not None and active['id'] != identity:
        return False
    allocation['active'] = None
    return True


def view(game, state):
    factions = {}
    if state is not None:
        for owner, row in state.extension['command_books']['factions'].items():
            factions[owner] = {key: row[key] for key in ('city_count', 'total', 'used')}
            factions[owner]['remaining'] = remaining(state, owner)
            active = active_allocation(state, owner)
            if active is not None:
                factions[owner]['allocation_flow'] = active
    return dict(schema=VIEW_SCHEMA, turn=state.turn if state else None,
                maximum=MAXIMUM, refresh_days=10, allocation_batch='confirm-v1',
                costs=dict(COSTS), factions=factions, city_departure_limit=CITY_DEPARTURES,
                city_departures=dict(Counter(_departures(state))) if state is not None else {})


def validate(game, state):
    pool = state.extension.get('command_books')
    if (not isinstance(pool, dict) or set(pool) != {'schema', 'turn', 'factions'}
            or pool['schema'] not in (SCHEMA, PREVIOUS_SCHEMA, LEGACY_SCHEMA) or type(pool['turn']) is not int
            or pool['turn'] != state.turn or not isinstance(pool['factions'], dict)
            or set(pool['factions']) != set(game.catalog.factions) - {'neutral'}):
        raise ValueError('Invalid faction command-book pool')
    schema = pool['schema']
    snapshot = set()
    for owner, row in pool['factions'].items():
        fields = {'city_count', 'city_ids', 'total', 'legacy_used', 'used', 'orders'}
        if (not isinstance(row, dict) or set(row) not in (fields, fields | {'allocation'})
                or type(row['city_count']) is not int or not 0 <= row['city_count'] <= len(game.catalog.map_cities)
                or not isinstance(row['city_ids'], list) or len(row['city_ids']) != row['city_count']
                or any(type(key) is not str or key not in state.cities for key in row['city_ids'])
                or row['city_ids'] != sorted(set(row['city_ids']))
                or snapshot.intersection(row['city_ids'])
                or type(row['total']) is not int or row['total'] != _grant(state, row['city_ids'], schema)
                or type(row['legacy_used']) is not int or not 0 <= row['legacy_used'] <= min(row['total'], row['city_count'])
                or type(row['used']) is not int or not row['legacy_used'] <= row['used'] <= row['total']
                or not isinstance(row['orders'], list) or len(row['orders']) > row['total']):
            raise ValueError('Invalid faction command-book balance')
        snapshot.update(row['city_ids'])
        used = row['legacy_used']
        tagged = []
        for order in row['orders']:
            order_fields = {'city', 'kind', 'cost'}
            if (not isinstance(order, dict) or set(order) not in (order_fields, order_fields | {'allocation_flow'})
                    or not isinstance(order['city'], str) or order['city'] not in state.cities
                    or not isinstance(order['kind'], str) or order['kind'] not in COSTS
                    or type(order['cost']) is not int or order['cost'] <= 0
                    or order['cost'] != cost(order['kind'])):
                raise ValueError('Invalid strategic order receipt')
            used += order['cost']
            if 'allocation_flow' in order:
                if order['kind'] not in ('allocate', 'recruit'):
                    raise ValueError('Invalid allocation receipt kind')
                tagged.append(order)
        if used != row['used']:
            raise ValueError('Strategic order ledger does not balance')
        if 'allocation' not in row:
            if tagged:
                raise ValueError('Allocation receipt has no flow ledger')
            continue
        allocation = row['allocation']
        if (not isinstance(allocation, dict) or set(allocation) != {'serial', 'active'}
                or type(allocation['serial']) is not int or not 1 <= allocation['serial'] <= row['total']
                or allocation['serial'] != len(tagged)):
            raise ValueError('Invalid allocation flow ledger')
        for serial, order in enumerate(tagged, 1):
            expected = f'{state.turn}:{owner}:{order["city"]}:{serial}'
            if order['allocation_flow'] != expected:
                raise ValueError('Invalid allocation flow identity')
        active = allocation['active']
        if active is not None:
            if (not isinstance(active, dict) or set(active) != {'id', 'city', 'receipt'}
                    or type(active['receipt']) is not int or active['receipt'] != len(row['orders']) - 1
                    or not row['orders'] or row['orders'][-1] is not tagged[-1]
                    or active['id'] != tagged[-1]['allocation_flow'] or active['city'] != tagged[-1]['city']
                    or state.cities[active['city']].owner != owner):
                raise ValueError('Invalid active allocation flow')
