"""Read-only projection for the military map. Never attached to ordinary turns."""
from . import city_economy, historical_campaigns, military_budget, observer, winter_travel
from .march_preview import route_parts


def incoming_neighbors(game, state, *, graph=None):
    """Collect each potential source once, including parallel and one-way routes."""
    if graph is None and 'travel' in state.extension and game.catalog.data.get('travel_hazards'):
        graph = game._directional_neighbors(game._known_routes(state), {})
    elif graph is None:
        graph = {}
        for a, b in game.catalog.data['links']:
            graph.setdefault(a, set()).add(b)
            graph.setdefault(b, set()).add(a)
    incoming = {key: [] for key in state.cities}
    pacts = {}
    for source, targets in graph.items():
        origin = state.cities.get(source)
        if origin is None or origin.owner == 'neutral':
            continue
        for key in targets:
            city = state.cities.get(key)
            if city is None or city.owner in (origin.owner, 'neutral'):
                continue
            pair = origin.owner, city.owner
            if pair not in pacts:
                pacts[pair] = historical_campaigns.allied(state, *pair)
            if not pacts[pair]:
                incoming[key].append(source)
    return incoming


def _troops(state, row):
    return sum(state.officers[i].troops for i in row['officers']
               if state.officers[i].alive and state.officers[i].faction_id == row['owner'])


def _columns(state, curves):
    # The dispatched path is still the order of record during an interruption.
    # Render a retreat request as a halt until the engine commits a return path.
    for row in state.extension.get('travel', {}).get('marches', ()):
        if state.player != observer.SEAT and row['owner'] != state.player:
            continue
        supply = row.get('supply', {})
        winter = supply.get('winter')
        elapsed = (winter['work'] / winter_travel.QUANTA if winter else
                   supply.get('route_days', supply.get('elapsed_days', 0)))
        if row['status'] == 'returning':
            kind = 'return'
        elif supply.get('retreat_requested'):
            kind = 'halt'
        elif row['kind'] == 'attack' and state.cities[row['target']].owner != row['owner']:
            kind = 'attack'
        else:
            kind = 'transfer'
        legs = []
        for leg in row['quote']['routes']:
            key = leg['id']
            if key not in curves:
                parts, forward = route_parts(leg, leg['from'], leg['to'])
                curves[key] = dict(start=leg['from'] if forward else leg['to'],
                                   d=''.join(p['d'] for p in parts))
            legs.append(dict(id=key, days=leg['days']))
        yield dict(owner=row['owner'], kind=kind, troops=_troops(state, row),
                   path=row['quote']['path'], legs=legs, elapsed=elapsed,
                   waiting=bool(row['status'] == 'waiting' or supply.get('waiting')
                                or (winter and winter.get('blocked'))))
    # Reinforcements can turn back midway. No complete reverse itinerary exists.
    for row in state.extension.get('battle_reinforcement_returns', ()):
        if state.player == observer.SEAT or row['owner'] == state.player:
            yield dict(owner=row['owner'], kind='reinforcement', troops=_troops(state, row),
                       path=[row['source']], legs=[], elapsed=0, waiting='waiting_credit' in row)


def snapshot(game, state, revision):
    marching = game._march_ids(state)
    absent = city_economy.absent_troops(game, state,marching=marching)
    from . import strategy
    routes = game._known_routes(state)
    graph = game._directional_neighbors(routes,{})
    incoming = incoming_neighbors(game, state, graph=graph)
    active = {key: military_budget.active_garrison(state, city, absent)
              for key, city in state.cities.items()}
    cities = {key: dict(active=active[key], reserves=city.reserves,
                        rivals=sorted(incoming[key], key=lambda k: (-active[k], k)))
              for key, city in state.cities.items()}
    curves = {}
    columns = list(_columns(state, curves))
    return dict(revision=revision, cities=cities, columns=columns, curves=curves,
                council=strategy.view(game,state,routes,graph,marching=marching))
