"""Disaster 1.3. Households displaced by quake_losses stay in a city ledger.

The road-disaster clock is the only automatic writer. Damage here is a subset
of the facility damage already charged in 1.2. Do not debit it a second time.
"""
from collections import Counter, defaultdict
from copy import deepcopy

from . import city_development, economy_rules, seismic_belts

VERSION = 4
FIELD = 'recovery'
BATCH = 500
GOLD_PER_POINT = 40
WORK = 3
INTERVAL = 3
UNIT = city_development.POPULATION_UNIT
MAX_POPULATION = city_development.LIMITS['population']
FIELDS = {'turn', 'damage', 'displaced', 'waiting', 'assisted', 'returned', 'moved'}


def sites(state):
    return state.extension.get('road_disasters', {}).get(FIELD, {})


def _penalty(points):
    return min(30, 2 * points)


def penalty(state, key):
    return _penalty(sites(state).get(key, {}).get('damage', 0))


def structural(degree, loss):
    """At VI only the additional damage to already weakened homes is structural."""
    return loss['damage_added'] if degree >= 7 else loss.get('extra_damage', 0)


def record(state, report):
    """Index the actual 1.2 losses. One row per origin, including neutral cities."""
    report[FIELD] = []
    for (_, degree), loss in zip(report['towns'], report['losses']):
        key = loss['city']
        damage = structural(degree, loss)
        people = loss['population_loss']
        report[FIELD].append([key, damage, people])
        if not (damage or people):
            continue
        add(state, key, damage, people)


def add(state, key, damage, people, *, cause=None):
    site = sites(state).setdefault(key, dict(turn=state.turn, damage=0, displaced=0, waiting=0,
                                            assisted=0, returned=0, moved={}))
    if seismic_belts.refugees(state):
        from . import refugees
        flight = site.setdefault('flight', refugees.empty(state))
        if cause:
            flight[cause] += people
            flight['last'] = state.turn
    # Hunger and war must not restart the structural repair clock.
    if not cause:
        site['turn'] = state.turn
    site['damage'] += damage
    site['waiting'] += people
    site['displaced'] += people


def repaired(state, key, amount):
    """Ordinary prevention orders repair structural damage first."""
    site = sites(state).get(key)
    if site:
        site['damage'] = max(0, site['damage']-amount)
        from . import seismic_damage
        impact = seismic_damage.sites(state).get(key)
        if impact:
            impact['wall'] = max(0, impact['wall']-amount*seismic_damage.WALL_WORK)


def rebuild(state, key, amount):
    state.extension['facilities']['cities'][key]['damage'] -= min(amount, sites(state)[key]['damage'])
    repaired(state, key, amount)


def _population(state, key):
    return state.extension['city_development']['cities'][key]


def _hundreds(n):
    return max(0, n)//UNIT*UNIT


def capacity(state, people):
    return max(0, people) if seismic_belts.coastal(state) else _hundreds(people)


def batch(state, key):
    # In v18 each origin and receiving city can handle 1% of residents.
    # One household group remains possible even after a complete evacuation.
    if not seismic_belts.seasonal(state):
        return BATCH
    return max(seismic_belts.population_step(state), capacity(state, _population(state,key)['population']//100))


def _home_room(state, key):
    return capacity(state, MAX_POPULATION-_population(state, key)['population'])


def house(state, key, people, *, assisted):
    site = sites(state)[key]
    _population(state, key)['population'] += people
    site['waiting'] -= people
    site['assisted' if assisted else 'returned'] += people


def _free_grain(state, city):
    from . import strategic_granary
    return strategic_granary.available(state, city)


def quote(state, city):
    """Plan from live stock. Normal command validation still runs at commit."""
    from . import disaster_costs, seismic_damage
    site = sites(state).get(city.id, {})
    waiting = site.get('waiting', 0)
    damage = site.get('damage', 0)
    wall = seismic_damage.wall_loss(state, city.id)
    rate = seismic_damage.WALL_WORK
    points = min(WORK, max(damage, (wall+rate-1)//rate))
    places = min(batch(state,city.id), waiting, _home_room(state, city.id)) if waiting else 0
    grain = min(places, capacity(state, _free_grain(state, city))) if places else 0
    next_repair = INTERVAL-(state.turn-site['turn'])%INTERVAL if damage or wall else None
    offer = dict(damage=damage, waiting=waiting, repair=points, gold=points*GOLD_PER_POINT,
                 places=places, grain=grain, penalty=_penalty(damage),
                 after_penalty=_penalty(max(0, damage-points)), next_repair=next_repair)
    if seismic_belts.coastal(state):
        offer['batch'] = batch(state, city.id)
        if not disaster_costs.enabled(state):
            offer['relief_gold'] = (grain+99)//100
    if impact := seismic_damage.sites(state).get(city.id):
        offer.update(wall=100-wall, wall_after=100-max(0, wall-rate*points),
                     spirit=seismic_damage.spirit_penalty(wall), dead=impact['dead'],
                     timers=dict(impact['timers']))
    return offer


def overview(state, cities):
    """Transpose completed moves once per view, never once per candidate."""
    from . import command_books, disaster_costs, seismic_damage, strategic_granary
    impacts = seismic_damage.sites(state)
    ledger = sites(state)
    if not ledger and not impacts:
        return
    received = Counter()
    for site in ledger.values():
        received.update(site['moved'])
    with strategic_granary.quote_commitments(state):
        for key in sorted(ledger.keys() | received.keys() | impacts.keys()):
            row, city = cities[key], state.cities[key]
            site = ledger.get(key, {})
            offer = quote(state, city)
            offer.update(received=received[key], moved=dict(site.get('moved', {})),
                         displaced=site.get('displaced', 0), assisted=site.get('assisted', 0),
                         returned=site.get('returned', 0))
            if 'flight' in site:
                offer['flight'] = deepcopy(site['flight'])
            offer['can_rebuild'] = bool(row['can_act'] and offer['repair'] and city.gold >= offer['gold']
                                        and command_books.can_spend(state, city.owner, 'rebuild_city'))
            ready = bool(row['can_act'] and offer['grain']
                         and command_books.can_spend(state, city.owner, 'relieve_city'))
            if disaster_costs.enabled(state):
                quotes = offer['relief_quotes'] = {}
                for actor, prevention in row['prevention_quotes'].items():
                    gold = disaster_costs.relief(offer['grain'], prevention['cost_basis'])
                    quotes[actor] = dict(gold=gold, can_relieve=ready and city.gold >= gold)
                offer['can_relieve'] = any(q['can_relieve'] for q in quotes.values())
            else:
                offer['can_relieve'] = ready and city.gold >= offer.get('relief_gold', 0)
            row[FIELD] = offer


def _neighbors(game, state, origins, *, cross_border=False):
    from .route_hazards import route_allowed
    edges = defaultdict(set)
    for road in game._known_routes(state):
        if road['mode'] != 'land':
            continue
        a, b = road['from'], road['to']
        for source, target in ((a, b), (b, a)):
            if (source in origins and target in state.cities and target != source
                    and (cross_border or state.cities[source].owner == state.cities[target].owner)
                    and route_allowed(game.catalog.data, road, source, target)):
                edges[source].add(target)
    return edges


def _host_room(state, key):
    site = sites(state).get(key)
    if site and (site['damage'] or site['waiting']):
        return 0
    town = state.extension['facilities']['cities'][key]['town']
    ceiling = economy_rules.TOWN_AGRICULTURE[town].population_cap
    room = capacity(state, ceiling - _population(state, key)['population'])
    if not room:
        return 0
    return min(batch(state,key), room, capacity(state, _free_grain(state, state.cities[key])))


def advance(game, state):
    """After current closures and shocks. Newly affected households get a full turn.

    No money or stock is silently spent. Host food is a readiness check.
    Residents join normal consumption after settlement. Each origin and host
    is bounded to one batch per turn. Slots are consumed as the batch proceeds.
    """
    from . import seismic_damage, strategic_granary, han_autonomy
    modern = han_autonomy.FIELD in state.extension
    ledger = sites(state)
    origins = []
    for key in sorted(ledger):
        site = ledger[key]
        age = state.turn-site['turn']
        if not age:
            continue
        if age % INTERVAL == 0 and (site['damage'] or seismic_damage.wall_loss(state, key)):
            rebuild(state, key, 1)
        if not site['waiting']:
            continue
        if not site['damage']:
            home = min(site['waiting'], _home_room(state, key))
            if modern:
                home = min(home, capacity(state, han_autonomy.ready(state,key)), batch(state,key))
            if home:
                house(state, key, home, assisted=False)
                game._note(state, f'{game.catalog.map_cities[key]["name"]}修復民居，{home}人返鄉。')
        if site['waiting'] and (modern or state.cities[key].owner != 'neutral'):
            origins.append(key)
    if not origins:
        return

    # Only this pass may share route and food quotes. A new turn, occupation,
    # repair, shipment or population change requires a new snapshot.
    edges = _neighbors(game, state, set(origins), cross_border=True) if modern else _neighbors(game, state, set(origins))
    with strategic_granary.quote_commitments(state):
        targets = sorted(set().union(*edges.values()))
        if modern:
            danger = han_autonomy.threatened(state)
            slots = {key: han_autonomy.host_room(game,state,key,danger) for key in targets}
        else:
            slots = {key: _host_room(state,key) for key in targets}
    for source in origins:
        dest = min(edges[source], key=lambda key: (-slots[key], key), default=None)
        if dest is None or not slots[dest]:
            continue
        site = ledger[source]
        people = min(site['waiting'], slots[dest])
        slots[dest] -= people
        _population(state, dest)['population'] += people
        site['waiting'] -= people
        site['moved'][dest] = site['moved'].get(dest, 0)+people
        field = state.extension['road_disasters'].get('field')
        if field is not None:
            field['moves'].append(dict(origin=source, target=dest, people=people))
        names = game.catalog.map_cities
        game._note(state, f'{names[source]["name"]}有{people}名災民遷入{names[dest]["name"]}。')


def validate(state, pool):
    ledger = pool.get(FIELD)
    if type(ledger) is not dict or not ledger.keys() <= state.cities.keys():
        raise ValueError('Disaster recovery cities')
    revised = seismic_belts.refugees(state)
    if revised:
        from . import refugees
        reserved = Counter()
    fields = FIELDS | {'flight'} if revised else FIELDS
    for key, site in ledger.items():
        if (type(site) is not dict or set(site) != fields
                or type(site['turn']) is not int or not 1 <= site['turn'] <= state.turn
                or type(site['damage']) is not int or not 0 <= site['damage'] <= 50
                or site['damage'] > state.extension['facilities']['cities'][key]['damage']
                or type(site['moved']) is not dict or key in site['moved']
                or not site['moved'].keys() <= state.cities.keys()
                or any(type(v) is not int or not 0 <= v <= 2**53-1 or v % seismic_belts.population_step(state)
                       for v in (site['displaced'], site['waiting'], site['returned'],
                                 site['assisted'], *site['moved'].values()))
                or any(not n for n in site['moved'].values())
                or site['waiting'] + site['returned'] + site['assisted']
                + sum(site['moved'].values())
                + (refugees.validate(state, key, site, reserved) if revised else 0) != site['displaced']):
            raise ValueError('Disaster recovery balance')


def validate_event(report):
    rows = report.get(FIELD)
    if type(rows) is not list or len(rows) != len(report['towns']):
        raise ValueError('Missing displacement receipt')
    for row, (key, degree), loss in zip(rows, report['towns'], report['losses']):
        if (type(row) is not list or len(row) != 3 or row[0] != key or type(row[1]) is not int
                or type(row[2]) is not int or row[1] != structural(degree, loss)
                or row[2] != loss['population_loss']):
            raise ValueError('Invalid displacement receipt')


def validate_loaded(state, items):
    """Where history is complete require the exact original displacement total."""
    ledger = sites(state)
    people, last, damage = Counter(), {}, Counter()
    complete = not items or items[0]['id'] == 1
    for event in items:
        if event['kind'] == 'quake_damage':
            key = event['city_ids'][0]
            loss = event['details']['loss']
            if loss['damage'] or loss['displaced'] or loss['wall']:
                people[key] += loss['displaced']
                damage[key] += loss['damage']
                last[key] = event['turn']
            continue
        if event['kind'] != 'earthquake':
            continue
        details = event['details']
        for (key, points, displaced), loss in zip(details[FIELD], details['losses']):
            if complete and 'aftershock' in details:
                # Repairs can lower the balance between receipts but never raise it.
                elapsed = max(0, event['turn'] - last.get(key, event['turn']) - 1)
                if loss['unrepaired'] > max(0, damage[key] - elapsed//INTERVAL):
                    raise ValueError('Unrecorded structural damage')
                if points or displaced:
                    damage[key] = loss['unrepaired']
            if points or displaced:
                people[key] += displaced
                damage[key] += points
                last[key] = event['turn']
    if seismic_belts.refugees(state):
        from .refugees import causes
        sources = causes(state)
        for key, site in ledger.items():
            people[key] += sum(site['flight'][k] for k in sources)
    if not last.keys() <= ledger.keys():
        raise ValueError('Missing recovery site')
    for key, site in ledger.items():
        if (complete and key not in last and not people[key]
                or site['displaced'] < people[key] or key in last and site['turn'] != last[key]
                or complete and (site['displaced'] != people[key] or site['damage'] > damage[key])):
            raise ValueError('Recovery history mismatch')
