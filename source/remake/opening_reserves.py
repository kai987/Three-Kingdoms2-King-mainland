"""Allocate existing budgets once, after the opening garrisons and households are final."""
from . import city_economy, fiscal, grain_rotation, payroll, public_granary, route_network, strategic_granary
from .errors import GameError


def _network(game, state):
    """Only two-way, friendly, usable connections. An isolated treasury stands alone."""
    cities = state.cities
    links = {k: set() for k, c in cities.items() if c.owner != 'neutral'}
    front, closed = set(), {}
    for route in game._known_routes(state):
        a, b = route['from'], route['to']
        if a not in links or b not in links:
            continue
        owner = cities[a].owner
        if owner != cities[b].owner:
            front.update((a, b))
            continue
        if route.get('one_way'):
            continue
        if owner not in closed:
            closed[owner] = route_network.denied(game, state, owner)
        if route['id'] not in closed[owner]:
            links[a].add(b)
            links[b].add(a)
    return links, front


def _districts(links):
    seen = set()
    for start in sorted(links):
        if start in seen:
            continue
        district = {start}
        todo = [start]
        while todo:
            other = links[todo.pop()] - district
            district.update(other)
            todo.extend(other)
        seen.update(district)
        yield sorted(district)


def _distribute(state, keys, field, excess, needs, links):
    """Fill the largest shortfalls from the nearest reachable surplus first."""
    for key in sorted((k for k in keys if needs[k]), key=lambda k: (-needs[k], k)):
        target = state.cities[key]
        layer = seen = {key}
        while layer and needs[key]:
            layer = set().union(*(links[k] for k in layer)) - seen
            seen = seen | layer
            for donor in sorted(layer, key=lambda k: (-excess[k], k)):
                n = min(needs[key], excess[donor])
                if not n:
                    continue
                city = state.cities[donor]
                if field == 'grain':
                    grain_rotation.move(state, city, target, n)
                    city.grain -= n
                    target.grain += n
                else:
                    city.gold -= n
                    target.gold += n
                needs[key] -= n
                excess[donor] -= n
                if not needs[key]:
                    break


def allocate(game, state, version):
    if (type(version) is not int or version != 2 or not grain_rotation.ledger(state)
            or state.extension.get('civic_affairs', {}).get('version') != 4):
        raise GameError('開局調儲需啟用郡縣財政與糧齡輪換。')
    links, front = _network(game, state)
    seats = public_granary.headquarters(game, state)
    troops = city_economy.garrison_grain(game, state)
    with strategic_granary.quote_commitments(state):
        for keys in _districts(links):
            if len(keys) == 1:
                continue
            money, grain, cash_gap, food_gap = {}, {}, {}, {}
            for key in keys:
                city = state.cities[key]
                due = payroll.monthly_due(state, city)
                monthly = grain_rotation.monthly_need(game, state, key, troops) + due['grain']
                seat = seats.get(city.owner) == key
                exposed = key in front or len(links[key]) == 1
                gold, rations = fiscal.commitments(state, city)
                # Retain works, earmarks, a full crop cycle and a deeper strategic reserve.
                keep = 24 if seat else 18 if exposed else 12
                # Only bridge actual openings below one quarter. Do not
                # spread small replenishments over every city of a large realm.
                need = 3 * monthly
                wages = 3 * due['gold']
                free = strategic_granary.available(state, city) - rations
                money[key] = max(0, city.gold - gold - max(500, keep * due['gold']))
                grain[key] = max(0, free - 500 - keep * monthly)
                cash_gap[key] = max(0, gold + wages - city.gold)
                food_gap[key] = min(public_granary.room(game, state, city, seats),
                                    max(0, need - free))
            _distribute(state, keys, 'gold', money, cash_gap, links)
            _distribute(state, keys, 'grain', grain, food_gap, links)
