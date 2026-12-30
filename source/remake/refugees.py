"""Disaster 1.13. A single ledger for the displaced, separate from troop travel.

Only the guarded road-disaster phase advances households. Orders may house
those still waiting, never a party that has already left. Rates are game
parameters per ten thousand. All numbers of people are whole population units.
"""

from . import seismic_belts, seismic_damage, seismic_recovery as recovery, strategic_granary

UNIT = recovery.UNIT
CAUSES = ('war', 'hunger', 'weather')
# Lower grades affect crops. Only disruptive conditions force an evacuation.
EVACUATION = {
    'flood': (0, 100, 300), 'typhoon': (0, 50, 200), 'drought': (0, 50, 150),
    'locust': (0, 0, 100), 'snow': (0, 0, 50), 'cold': (0, 0, 50),
    'dust': (0, 0, 50), 'hail': (0, 0, 50), 'frost': (0, 0, 50),
}


# Seasonal rules. One household can leave only once even under compound
# hazards. Rates refer to the population still living in the city this turn.
SEASONAL_EVACUATION = {
    'flood': (50, 250, 800), 'typhoon': (40, 180, 600), 'drought': (30, 130, 450),
    'locust': (25, 100, 350), 'snow': (15, 70, 220), 'cold': (10, 50, 180),
    'dust': (10, 40, 150), 'hail': (10, 35, 120), 'frost': (10, 35, 120),
}


def weather_rate(kinds, seasonal, state=None, city=None):
    from .irrigation import residual
    def loss(kind, n):
        return residual(state, city, kind, state.turn, n) if state else n

    if not seasonal:
        return max((loss(k, EVACUATION[k][n-1]) for k,n in kinds.items() if k in EVACUATION), default=0)
    remaining = 10000
    for kind, rates in SEASONAL_EVACUATION.items():
        if kind in kinds:
            remaining = remaining * (10000-loss(kind, rates[kinds[kind]-1])) // 10000
    return min(1500, 10000-remaining)


def causes(state):
    from . import epidemics
    return (*CAUSES, 'epidemic') if epidemics.impacts(state) else CAUSES


def empty(state=None):
    return dict.fromkeys(causes(state), 0) | dict(last=0, transit=None, lost=0)


def share(population, rate, state=None):
    step = seismic_belts.population_step(state)
    return population * rate // (10000*step) * step


def displace(state, key, cause, people):
    if not people:
        return
    district = recovery._population(state, key)
    if cause not in causes(state) or people % seismic_belts.population_step(state) or not 0 < people <= district['population']:
        raise ValueError('Invalid evacuation')
    district['population'] -= people
    recovery.add(state, key, 0, people, cause=cause)


def after_battle(state, battle):
    """Called once by battle-result acceptance, including AI versus AI."""
    key = battle['target']
    rate = 300 if battle['outcome'] == 'victory' else 100
    displace(state, key, 'war', share(recovery._population(state, key)['population'], rate, state))


def _weather(state, hits):
    seasonal = seismic_belts.seasonal(state)
    for key, kinds in hits.items():
        rate = weather_rate(kinds, seasonal, state, key)
        if rate:
            protection = state.extension['facilities']['cities'][key]['preparedness']
            rate = rate * (100-protection*2//3) // 100
            displace(state, key, 'weather', share(recovery._population(state, key)['population'], rate, state))


def _advance_home(state, key, site):
    age = state.turn-site['turn']
    if age and age % recovery.INTERVAL == 0 and (site['damage'] or seismic_damage.wall_loss(state, key)):
        recovery.rebuild(state, key, 1)
    flight = site['flight']
    quiet = state.turn-max(site['turn'], flight['last'])
    if quiet >= recovery.INTERVAL and site['waiting'] and not site['damage']:
        # Local recovery is gradual. A grainless town cannot repatriate a camp.
        from . import han_autonomy
        food = (han_autonomy.ready(state,key) if han_autonomy.FIELD in state.extension
                else recovery._free_grain(state, state.cities[key]))
        room = min(site['waiting'],recovery.batch(state,key),recovery._home_room(state,key),
                   recovery.capacity(state,food))
        if room:
            recovery.house(state, key, room, assisted=False)
    return quiet > 0 and site['waiting'] > 0


def _arrive(state, source, site, edges, slots):
    flight = site['flight']
    party = flight['transit']
    if party is None:
        return
    flight['transit'] = None
    target, people = party['target'], party['people']
    # A closed leg or failed reception sends the unplaced party back to camp.
    # Only an interrupted journey without food at origin incurs exposure losses.
    arrived = min(people, slots[target]) if target in edges[source] else 0
    stranded = people-arrived
    lost = share(stranded, 2000, state) if not recovery._free_grain(state, state.cities[source]) else 0
    flight['lost'] += lost
    site['waiting'] += stranded-lost
    if arrived:
        slots[target] -= arrived
        recovery._population(state, target)['population'] += arrived
        site['moved'][target] = site['moved'].get(target, 0)+arrived
        state.extension['road_disasters']['field']['moves'].append(
            dict(origin=source, target=target, people=arrived))


def _migrate(game, state, ledger, origins):
    # Snapshot only this settlement. Rebuild after ownership, damage, population,
    # food commitments, roads or discoveries change. No path search per family.
    edges = recovery._neighbors(game, state, set(origins), cross_border=True)
    from . import epidemics
    if epidemics.enabled(state):
        closed = {k for k in epidemics.sites(state) if epidemics.isolated(state,k)}
        for key in origins:
            if key in closed:
                edges[key].clear()
            else:
                edges[key].difference_update(closed)
    targets = set().union(*edges.values())
    from . import han_autonomy
    attacked = han_autonomy.threatened(state) if han_autonomy.FIELD in state.extension else set()
    room = (lambda k: han_autonomy.host_room(game,state,k,attacked)) if han_autonomy.FIELD in state.extension else (
        lambda k: recovery._host_room(state,k))
    slots = {key: room(key) for key in targets if han_autonomy.inhabited(state,key)}
    for source in origins:
        edges[source].intersection_update(slots)
        _arrive(state, source, ledger[source], edges, slots)
    # Arrivals consumed real housing capacity. Recheck before reserving next
    # turn's intake. Newly stranded people can close a previously safe camp.
    dirty = {m['target'] for m in state.extension['road_disasters']['field']['moves']}
    for key in dirty:
        slots[key] = room(key)
    for key in origins.keys() & slots.keys():
        if ledger[key]['waiting']:
            slots[key] = 0
    for source, can_leave in origins.items():
        if not can_leave:
            continue
        site = ledger[source]
        owner = state.cities[source].owner
        target = min((k for k in edges[source] if slots[k]),
                     key=lambda k: (state.cities[k].owner != owner, -slots[k], k), default=None)
        if target is None:
            continue
        people = min(site['waiting'], slots[target], recovery.batch(state,source))
        site['waiting'] -= people
        site['flight']['transit'] = dict(target=target, people=people)
        slots[target] -= people
        game._note(state, f'{game.catalog.map_cities[source]["name"]}有{people}名流民前往'
                   f'{game.catalog.map_cities[target]["name"]}，下旬查驗接收。')


def advance(game, state, hits):
    _weather(state, hits)
    ledger = recovery.sites(state)
    if not ledger:
        return
    with strategic_granary.quote_commitments(state):
        origins = {}
        for key in sorted(ledger):
            site = ledger[key]
            ready = _advance_home(state, key, site)
            if ready or site['flight']['transit']:
                origins[key] = ready
        if origins:
            _migrate(game, state, ledger, origins)


def validate(state, key, site, reserved):
    sources = causes(state)
    flight = site['flight']
    if (type(flight) is not dict or flight.keys() != empty(state).keys()
            or any(type(n) is not int or not 0 <= n <= 2**53-1 or n % seismic_belts.population_step(state)
                   for n in (flight[k] for k in (*sources, 'lost')))
            or type(flight['last']) is not int or not 0 <= flight['last'] <= state.turn
            or bool(flight['last']) != any(flight[k] for k in sources)
            or sum(flight[k] for k in sources) > site['displaced']):
        raise ValueError('Displacement source totals')
    party = flight['transit']
    if party is None:
        return flight['lost']
    # Populations can change after dispatch (epidemic, recruitment, battle).
    # Check the hard ceiling here, not a newly recomputed departure allowance.
    ceiling = (recovery.capacity(state, recovery.MAX_POPULATION//100)
               if seismic_belts.seasonal(state) else recovery.BATCH)
    if (type(party) is not dict or set(party) != {'target','people'}
            or type(party['target']) is not str or party['target'] not in state.cities or party['target'] == key
            or type(party['people']) is not int or party['people'] % seismic_belts.population_step(state)
            or not 0 < party['people'] <= ceiling):
        raise ValueError('Migration party')
    reserved[party['target']] += party['people']
    if reserved[party['target']] > ceiling:
        raise ValueError('Migration slots')
    return party['people'] + flight['lost']


def validate_loaded(game, state):
    # The outbound party belongs to this very turn. Historical arrivals may
    # predate annexations and closures, so only check currently open trips.
    trips = {key: site['flight']['transit']['target'] for key, site in recovery.sites(state).items()
             if site['flight']['transit']}
    if trips:
        edges = recovery._neighbors(game, state, set(trips), cross_border=True)
        if any(target not in edges[key] for key, target in trips.items()):
            raise ValueError('Migration route')
