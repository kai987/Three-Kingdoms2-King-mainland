"""Batch jobs on the native Rust library or the campaign Worker's WASM instance."""
from collections import OrderedDict
import json

from . import march_core

_web_call = None
_web_batch = None
_web_catalog = None
_web_context = None
_web_route_indices = {}
_web_legs = OrderedDict()


def install_web(call, batch=None):
    global _web_call, _web_catalog, _web_context, _web_batch
    _web_batch = batch
    if call is not _web_call:
        _web_catalog = _web_context = None
        _web_route_indices.clear()
        _web_legs.clear()
    _web_call = call


def enabled():
    return _web_call is not None or march_core.enabled()


def _split_request(payload, field):
    """Partition only independent rows. No campaign object crosses the boundary."""
    from pyodide.ffi import can_run_sync, run_sync
    if not can_run_sync():
        return None
    jobs = payload[field]
    mid = (len(jobs) + 1) // 2
    suffix = dict(payload, **{field: jobs[mid:]})
    raw = json.dumps(suffix, separators=(',', ':'), allow_nan=False)
    pending = _web_batch(raw)
    if not pending:
        return None
    try:
        left = _web_request(**dict(payload, **{field: jobs[:mid]}))
    finally:
        result = run_sync(pending)
    # Timeout or missing worker: repeat just the pure quote on this instance.
    if not result:
        result = _web_call(raw)
    right = json.loads(result)
    if not right['ok']:
        raise ValueError(right['error'])
    return left + right['value']


def _web_request(**payload):
    raw = json.dumps(payload, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    if (payload['op'] == 'restore_route_legs' and 'catalog_routes' in payload
            and len(payload.get('checks', ())) == 1):
        return march_core._leg_value(_web_legs, raw, _web_call)
    reply = json.loads(_web_call(raw))
    if not reply['ok']:
        raise ValueError(reply['error'])
    return reply['value']


def invoke(op, *, data=None, **payload):
    global _web_catalog, _web_context
    if _web_call is None:
        return march_core.invoke(op, data=data, **payload)
    if _web_batch and op in ('city_grain_forecasts', 'survey_paths'):
        # The worker boundary costs more than a short forecast on smaller
        # realms. Keep large realms and full tactical formations parallel.
        field, threshold = ('cities', 64) if op == 'city_grain_forecasts' else ('actors', 8)
        if len(payload[field]) >= threshold:
            result = _split_request(dict(payload, op=op), field)
            if result is not None:
                return result
    if data is not None:
        if data is not _web_catalog:
            if _web_context is not None:
                _web_request(op='unregister', context=_web_context)
                _web_catalog = _web_context = None
            _web_context = _web_request(op='register', data=march_core.config_for(data))
            _web_catalog = data
            _web_legs.clear()
            _web_route_indices.clear()
            for field in ('travel_routes', 'exploration_routes'):
                for i, road in enumerate(data.get(field, ())):
                    _web_route_indices[id(road)] = (field, i, None)
                    for j, part in enumerate(road.get('transit_variants', ())):
                        _web_route_indices[id(part)] = (field, i, j)
        if op == 'restore_route_legs':
            # The verified browser catalog is immutable. Refer to its authored
            # roads by position; callers supplying independent roads send them.
            paths = [_web_route_indices.get(id(route)) for route in payload['routes']]
            if all(path is not None for path in paths):
                del payload['routes']
                payload['catalog_routes'] = paths
        payload['context'] = _web_context
    return _web_request(op=op, **payload)


class _RoadPair:
    """Private, directional lookup. Most pre-priced directions are never read."""
    __slots__ = ('road', 'deltas', 'private')

    def __init__(self, road, deltas):
        self.road, self.deltas = road, deltas
        self.private = {}

    def __getitem__(self, source):
        if source not in self.private:
            delta = self.deltas[source]
            # Rust serializes object keys in order, including nested drawing
            # geometry. Order is significant for the compressed save checksum.
            # Each caller owns its route, including both directions' lists.
            if isinstance(delta, dict):
                # Freeze only the first time this direction is used during
                # the month. Further turns only decode a private result.
                delta = self.deltas[source] = json.dumps(
                    self.road | delta, sort_keys=True, ensure_ascii=False, allow_nan=False,
                    separators=(',', ':'))
            self.private[source] = None if delta is None else json.loads(delta)
        return self.private[source]


def price_roads(batch, routes, month, dated):
    """Reuse only monthly directed physical costs across AI transactions.

    One book per campaign. Closures, weather, troop profiles and access
    are applied later. Never expose stored legs to mutable game state.
    """
    import pickle
    data = batch['catalog']
    book = batch.get('road_book')
    missing = routes
    if book is not None:
        # The browser registers a verified, immutable graph. Mutable native
        # callers need value-based keys, even for nested coordinate edits.
        registered = _web_call is not None and data is _web_catalog
        rules = None if registered else pickle.dumps(tuple(
            data.get(k) for k in ('travel_rules', 'travel_hazards', 'city_coordinates')), protocol=5)
        if (book.get('month') != month or book['catalog'] is not data
                or book['rules'] != rules or book['backend'] is not _web_call):
            book.clear()
            book.update(month=month, catalog=data, rules=rules, backend=_web_call, rows={})
        prior = book['rows']
        stamps, missing = {}, []
        for raw in routes:
            key = id(raw)
            stamp = None if registered and key in _web_route_indices else pickle.dumps(raw, protocol=5)
            row = prior.get(key)
            if row is not None and row[0] is raw and row[1] == stamp:
                dated[key] = _RoadPair(raw, row[2])
            else:
                stamps[key] = stamp
                missing.append(raw)
    if missing:
        # A single pair is cheaper to restore in full. Multi-road batches
        # use field deltas, retaining the sorted Rust object order in saves.
        compact = len(missing) > 1
        legs = invoke('restore_route_legs', data=data, routes=missing, both_directions_month=month,
                      **({'patches': True} if compact else {}))
        for i, raw in enumerate(missing):
            key = id(raw)
            pair = {raw['from']: legs[2*i], raw['to']: legs[2*i+1]}
            if book is not None and (len(prior) < 2048 or key in prior):
                prior[key] = raw, stamps[key], pair
            dated[key] = _RoadPair(raw, pair)


def _filtered_engine(game, excluded, phase):
    if not excluded:
        return game
    from copy import copy
    denied = frozenset(excluded)
    key = 'filtered_supply_graph', denied
    cache = phase[1] if phase is not None and phase[0] is game.catalog.data else {}
    if key not in cache:
        catalog = copy(game.catalog)
        catalog.data = {**catalog.data, **{
            field: [r for r in catalog.data.get(field, ()) if r['id'] not in denied]
            for field in ('travel_routes', 'exploration_routes')}}
        cache[key] = catalog, (catalog.data, {})
    engine = copy(game)
    engine.catalog, scoped = cache[key]
    if phase is not None and phase[0] is game.catalog.data:
        engine._ai_routes = scoped
    return engine


def routes(game, state, owner, pairs, *, excluded=(), prepared_directions=None):
    from . import winter_weather
    winter = winter_weather.movement(state)
    phase = getattr(game, '_ai_routes', None)
    if not winter:
        if not getattr(game, '_supply_search', None) or phase is None or phase[0] is not game.catalog.data:
            from .route_network import denied
            from .historical_campaigns import transit_owners
            permitted = transit_owners(state, owner)
            closed = denied(game, state, owner, permitted=permitted)
            snapshot = march_core.state_input(state, owner, denied=closed, permitted=permitted)
            return invoke('strategic_routes', data=game.catalog.data, **snapshot,
                          owner=owner, pairs=tuple(pairs), excluded=excluded)
        # The clear-weather native batch accepts only friendly endpoints.
        pairs = [(a, b) for a, b in pairs if a != b and a in state.cities and b in state.cities
                 and state.cities[a].owner == owner and state.cities[b].owner == owner]
        if not pairs:
            return {}
    engine = _filtered_engine(game, excluded, phase)
    kwargs = {} if prepared_directions is None else {'prepared_directions': prepared_directions}
    quotes = engine._python_supply_paths(state, owner, pairs, **kwargs)
    if winter:
        return quotes
    return {key: quotes[key] for key in sorted(quotes) if quotes[key] is not None}
