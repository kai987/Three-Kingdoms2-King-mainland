"""Emergency cargo and storage works at fresh AI queue entry, before strategic planning."""
from collections import defaultdict

from . import (agriculture, city_economy, command_books, disaster_response, facilities, fiscal, granary_safety as safety,
               logistics, public_granary, regional_hazards, strategic_granary, workforce, industry)


def risk(game, state, key, weather, ignition):
    """Known conditions only. Watch exposed river towns before the summer flood season."""
    wet = key in game.catalog.disaster_river_cities and state.month in (4, 5, 6, 7)
    snow = state.month in (11, 12, 1, 2) and game.catalog.data['city_coordinates'][key][1] > 38
    storm = max((weather.get(k, 0) for k in ('typhoon', 'flood', 'snow', 'hail')), default=0)
    return (ignition + 10*wet + 8*snow + 10*storm
            + (100-safety.site(state, key).get('durability', 100))//2)


def _transfer(game, state, cities, monthly, risks, seats, owner):
    """One convoy at most. Restrict dispatch to specific donors with unpromised surplus."""
    needy = [c for c in cities if c.grain < monthly[c.id] and
             (risks[c.id] >= 12 or safety.site(state, c.id).get('durability', 100) < 100)]
    relief = bool(needy)
    if not relief and (state.day != 1 or command_books.remaining(state, owner) < 3):
        return False
    floors = {}
    with strategic_granary.quote_commitments(state):
        for city in cities:
            key = city.id
            if not relief and (risks[key] < 14 or city.grain < public_granary.capacity(game, state, city, seats)*3//4):
                continue
            if city.grain <= 2 * monthly[key]:
                continue
            available = strategic_granary.available(state, city)
            gold, floor = fiscal.floors(state, city, grain=2*monthly[key])
            floor += city.grain - available
            if floor < city.grain:
                floors[key] = (gold, floor)
    if not floors:
        return False
    targets = needy if relief else [c for c in cities if risks[c.id] < 10 and c.id not in floors]
    targets = [c for c in targets if public_granary.room(game, state, c, seats) > 0]
    if not targets:
        return False
    target = min(targets, key=lambda c: (c.grain*100//max(1, monthly[c.id]), risks[c.id], c.id))
    goal = (2 * monthly[target.id] if relief else
            min(target.grain+5000, public_granary.capacity(game, state, target, seats)*3//4))
    if goal <= target.grain:
        return False
    # Domestic planning normally opens rear-depot policies later in this
    # phase. Resolve the same front line before the first emergency dispatch.
    logistics.prepare_ai(game, state, owner)
    sent = logistics.dispatch_ai_supply(game, state, target, 0, goal, max_turns=6, payroll_floors=floors)
    if sent and state.player == 'observer':
        game._note(state, ('災後運糧救濟' if relief else '防災分倉轉運')+' · '+game.catalog.map_cities[target.id]['name'])
    return sent


def run_ai(game, state):
    if not safety.enabled(state) or state.phase != 'ai' or state.extension['ai_queue']:
        return
    pool = state.extension['public_granary']
    if pool['ai_turn'] == state.turn:
        return
    pool['ai_turn'] = state.turn
    weather = regional_hazards.current(state)
    ignition, _ = safety.fire_risks(game, state, weather)
    regions, risks = defaultdict(list), {}
    for key, city in state.cities.items():
        if city.owner == state.player or not facilities._ready(state, city.owner):
            continue
        regions[city.owner].append(city)
        risks[key] = risk(game, state, key, weather.get(key, {}), ignition[key])
    if not regions:
        return
    absent = game._march_ids(state) | facilities._battle_ids(state)
    monthly = city_economy.garrison_grain(game, state, absent=absent)
    for key in risks:
        monthly[key] += city_economy.civilian_grain(state.extension['city_development']['cities'][key]['population'],
                                                   state.extension['facilities']['cities'][key]['town'], state=state)
    seats = public_granary.headquarters(game, state)
    # Dispatch can change officer availability and transport labor. Build the
    # personnel and labor indices only after the last convoy has departed.
    for owner, cities in sorted(regions.items()):
        if len(cities) > 1 and command_books.can_spend(state, owner, 'dispatch_transport'):
            _transfer(game, state, cities, monthly, risks, seats, owner)
    absent = game._march_ids(state) | facilities._battle_ids(state)
    batch = workforce.index(state, industry.pool(state))
    unstocked = {}
    for owner, cities in sorted(regions.items()):
        if not command_books.can_spend(state, owner, 'expand_granary'):
            continue
        def priority(city):
            hp = safety.site(state, city.id).get('durability', 100)
            return hp, -risks[city.id], -city.grain, city.id
        for city in sorted(cities, key=priority):
            key = city.id
            hp = safety.site(state, key).get('durability', 100)
            if hp == 100 and (risks[key] < 12 or state.day != 1 or command_books.remaining(state, owner) < 3):
                continue
            if city.grain < monthly[key] and hp > 50:
                continue
            plan = safety.service(state, key, batch)
            if not plan.get('work') or plan['free'] < plan['workers']:
                continue
            budget = city.gold - plan['gold'] - fiscal.floors(state, city)[0]
            if budget < 0:
                continue
            actor, _ = disaster_response._personnel(game, state, city, absent, None)
            if actor is None:
                continue
            if not plan['material']:
                if hp < 100 and budget >= 8:
                    unstocked.setdefault(owner, []).append((city, budget))
                continue
            facilities.expand_granary(game, state, dict(city=key, actor=actor, work=plan['work']), owner, batch=batch)
            break
    if unstocked:
        _source_repairs(game, state, unstocked, batch)


# Only physical routes, permissions and paths are reused across material bids.
# Gathering/dispatch change stocks and carriers (updated below), never routes.
@agriculture.duty_scope
def _source_repairs(game, state, unstocked, batch):
    """One actual materials order per realm. Never credit cargo before arrival."""
    from . import merchandise
    p = industry.pool(state)
    held = industry.incoming(p)
    neighbors = defaultdict(set)
    for edge in game._known_routes(state):
        a, b = edge['from'], edge['to']
        neighbors[b].add(a)
        if not edge.get('one_way'):
            neighbors[a].add(b)
    for owner, waiting in unstocked.items():
        if command_books.remaining(state, owner) < 2 or not command_books.can_spend(state, owner, 'strategy'):
            continue
        for city, budget in waiting:
            key = city.id
            if any(held.get((key, g)) for g in ('timber', 'tools')):
                continue
            if 'timber' in industry.materials(p['stage'], key) and industry.room(p, key, 'timber', held):
                industry.gather(state, city, p, p['towns'][key], 'timber', held)
                break
            # Landlocked towns often lack local wood. Search outward in
            # rings, but use normal trade permissions, quotas, ETAs and cash.
            seen = frontier = {key}
            offers = []
            for _ in range(3):
                frontier = {src for dst in frontier for src in neighbors[dst]} - seen
                seen = seen | frontier
                for src in sorted(frontier):
                    if src not in p['towns'] or state.cities[src].owner in ('neutral', state.player):
                        continue
                    for good in ('timber', 'tools'):
                        if industry.stock(p['towns'][src], good) <= 1:
                            continue
                        bids = merchandise.quotes(game, state, p, city, state.cities[src],
                                                  good, 1, held, barter=False, batch=batch)
                        offers.extend(q for q in bids if q['days'] <= 90 and q['cash']+q['fee'] <= min(budget, 120))
                if offers or not frontier:
                    break
            if offers:
                bid = min(offers, key=lambda q: (q['days'], q['cash']+q['fee'], q['source']))
                merchandise.dispatch(state, p, bid)
                # Keep the read pass current for subsequent buyers and sellers.
                for leg in bid['cargo']:
                    batch.field[leg['from']]['carriers'] += workforce.shipment(leg['amount'])
                    for endpoint in (leg['from'], leg['to']):
                        pair = endpoint, leg['good']
                        held[pair] = held.get(pair, 0)+leg['amount']
                break
