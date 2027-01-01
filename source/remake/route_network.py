"""Resolve physical road sections into the currently active city graph.

The map keeps one shared painted road. A road which really meets an active
city must stop there for control and daily supply; an absent city leaves the
same physical road continuous. Immutable section quotes are compiled once,
so the Python reference and Rust/WASM consume identical distances and IDs.
"""


def available(route, year=None, month=None):
    window = route.get('availability')
    if year is None:
        return True
    date = (year, month)
    if window and (('from' in window and date < tuple(window['from']))
                   or ('to' in window and date >= tuple(window['to']))):
        return False
    if not route.get('closures'):
        return True
    return not any(tuple(period['from']) <= date < tuple(period['to'])
                   for period in route['closures'])


def variants(routes):
    """All immutable identities, including a bypass used before city creation."""
    for route in routes:
        yield route
        yield from route.get('transit_variants', [])


def valid_departure(route, catalog, year, month):
    """Validate a saved leg against its departure, never today's new cities."""
    return (not route.get('transit_variants') and available(route, year, month)
            and (not route.get('via') or set(route['via']).isdisjoint(catalog.active_city_ids(year, month))))


def effective(routes, cities=None, year=None, month=None, *, blocked=()):
    """Use only consecutive active stops, never jump over a live city."""
    active = None if cities is None else set(cities)
    result = []
    for route in routes:
        if not available(route, year, month):
            continue
        sections = route.get('transit_variants')
        if not sections:
            if not blocked or route['id'] not in blocked:
                result.append(route)
            continue
        for section in sections:
            if blocked and section['id'] in blocked:
                continue
            if active is None or (section['from'] in active and section['to'] in active
                    and not active.intersection(section['via'])):
                result.append(section)
    return result


def _attack_exempt(owner, a, b, enemy):
    if a == owner:
        return b
    if b == owner:
        return a
    return enemy


def attack_denied(game, state, owner, ident):
    """One direct leg. Re-read control and treaties even in the same AI phase."""
    entry = game.catalog.data.get('transit_control', {}).get(ident)
    if not entry:
        return False
    from .historical_campaigns import transit_allowed
    cities = state.cities
    a, b, *via = entry
    exempt = _attack_exempt(owner, getattr(cities.get(a), 'owner', None),
                            getattr(cities.get(b), 'owner', None), getattr(game, '_relief_enemy', None))
    return any(k in cities and cities[k].owner != exempt and
               not transit_allowed(state, owner, cities[k].owner) for k in via)


def denied(game, state, owner, *, attacks=False, permitted=None):
    """Filter physical legs before path search, without changing geography.

    Shared inputs are immutable city catchments. Only the current owners of
    active cities matter. Open sea has no owner. During an AI phase reuse one
    decision per ownership/alliance snapshot, never per date alone.
    """
    from .historical_campaigns import transit_owners
    data = game.catalog.data
    control = data.get('transit_control')
    naval = frozenset()
    if 'strategy_council' in state.extension:
        from .strategy import closures
        naval = closures(state, owner)
    if not control:
        return naval
    owners = {k: c.owner for k, c in state.cities.items()}
    if permitted is None:
        permitted = transit_owners(state, owner)
    enemy = getattr(game, '_relief_enemy', None)
    phase = getattr(game, '_ai_routes', None)
    cache = phase[1] if phase is not None and phase[0] is data else None
    if cache is not None:
        snapshot = tuple(owners.items())
        key = 'transit', owner, attacks, enemy, snapshot, permitted, naval
        if key in cache:
            return cache[key]
        # Most owners use the same occupation snapshot. Group identical
        # constraints once, then price diplomacy and naval closures live.
        index = cache.get('transit_territory')
        if index is None or index[0] != snapshot:
            zones = {}
            for ident, (a, b, *via) in control.items():
                endpoints = owners.get(a), owners.get(b)
                for k in via:
                    if k in owners:
                        zones.setdefault((*endpoints, owners[k]), set()).add(ident)
            cache['transit_territory'] = snapshot, zones
        else:
            zones = index[1]
        closed = set(naval)
        for (a, b, holder), routes in zones.items():
            if holder not in permitted and holder != (_attack_exempt(owner, a, b, enemy) if attacks else enemy):
                closed.update(routes)
        cache[key] = frozenset(closed)
        return cache[key]
    closed = set(naval)
    for ident, (a, b, *via) in control.items():
        # A direct attack may enter only the target's own territory. For
        # ordinary movement even a friendly destination grants no exemption.
        exempt = _attack_exempt(owner, owners.get(a), owners.get(b), enemy) if attacks else enemy
        if any(k in owners and owners[k] not in permitted and owners[k] != exempt for k in via):
            closed.add(ident)
    return frozenset(closed)


def usable(game, state, owner, *, attacks=False):
    blocked = denied(game, state, owner, attacks=attacks)
    return (r for r in game._known_routes(state) if r['id'] not in blocked)
