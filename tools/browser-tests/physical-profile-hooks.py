"""Optional Chromium diagnostic. Runs after observer-runtime-hooks.py, outside acceptance."""
import inspect
from types import CodeType

_caches = {}
for _module, _names in {
    'winter_travel': '_planning_forecasts _parts_for_leg closed_at_node medium',
    'winter_forecast': '_estimate_uncached _legs _base _route _profile ration_profile _net_cargo',
    'winter_transport': 'seasonal_meals',
    'march_supply': 'ration_units',
    'regional_procurement': 'landed_cents _entity Planner._sources',
    'logistics': '_fronts planning_inbound',
    'market_pricing': 'snapshot',
    'army_relief': 'net_cargo',
    'granary_demand': 'held_deliveries',
    'transport_demands': 'city_shortage reserves',

    'transport_allocation': 'Candidate.__init__',
    'transport_offer_cache': 'CityOfferCache.after_order',
    'city_economy': 'production_basis',
    'winter_agriculture': 'multiplier planning_multiplier',
    'faction_economy': 'capacity _forecast_months',
}.items():
    _mod = importlib.import_module('remake.' + _module)
    for _name in _names.split():
        _fn = _mod
        for _part in _name.split('.'):
            _fn = getattr(_fn, _part)
        if hasattr(_fn, 'cache_info'):
            _caches[_module + '.' + _name] = (_fn, _fn.cache_info())
        if not inspect.isgeneratorfunction(inspect.unwrap(_fn)):
            _watch(_module + '.' + _name, inspect.unwrap(_fn))

from remake.transport_candidates import Pass
for _code in Pass.trip.__code__.co_consts:
    if isinstance(_code, CodeType) and _code.co_name == 'directed':
        _codes[_code] = 'transport_candidates.Pass.trip.directed'
        _monitor.set_local_events(_tool, _code, _events)

# Attribute inclusive time between executed source lines. Calls on one line
# are included, so these rows overlap the function table. Measure selected
# preparation sites only; tracing individual projection iterations biases them.
_lines_tool = _monitor.COVERAGE_ID
_monitor.use_tool_id(_lines_tool, 'physical preparation lines')
_positions = {}
_lines = defaultdict(lambda: [0, 0.0])
def _physical_line(code, line):
    now = perf_counter()
    key = _positions.get(code)
    if key is not None:
        previous, start = key
        row = _lines[(code, previous)]
        row[0] += 1
        row[1] += now - start
    _positions[code] = line, perf_counter()
def _physical_return(code, offset, value):
    _physical_line(code, 0)
    _positions.pop(code)
_monitor.register_callback(_lines_tool, _monitor.events.LINE, _physical_line)
_monitor.register_callback(_lines_tool, _monitor.events.PY_RETURN, _physical_return)
_monitor.register_callback(_lines_tool, _monitor.events.PY_YIELD, _physical_return)
for _code, _name in _codes.items():
    if _trace_prep_lines and _name in ('winter_forecast._estimate_uncached', 'winter_forecast.estimate',
                 'winter_travel._planning_forecasts', 'regional_procurement.Planner._source_offer',
                 'regional_procurement.Planner.options', 'transport_candidates.Pass.trip',
                 'faction_economy._monthly_schedule','transport_candidates.Pass._city_offer_page'):
        _monitor.set_local_events(_lines_tool, _code, _monitor.events.LINE | _monitor.events.PY_RETURN | _monitor.events.PY_YIELD)
_gc_by_owner = defaultdict(lambda: [0, 0, 0.])
_active_gc = None
def _scoped_collection(phase, info):
    global _active_gc
    if phase == 'start':
        _active_gc = (_stack[-1][0] if _stack else 'unattributed', perf_counter())
    elif _active_gc is not None:
        owner, start = _active_gc
        result = _gc_by_owner[owner]
        result[0] += 1
        result[1] += info['collected']
        result[2] += (perf_counter()-start)*1000
        _active_gc = None

gc.callbacks.append(_scoped_collection)
_cache_counts = defaultdict(int)
if _trace_prep_lines:
    from remake import winter_travel as _travel
    _original_buckets = _travel._planning_forecasts
    def _count_bucket(game, state, quote):
        window = _travel._quote_window.get()
        if window is None or window[0] is not game or window[1] is not state or not quote.get('routes'):
            _cache_counts['unscoped'] += 1
            return _original_buckets(game, state, quote)
        objects, shapes = window[2:4]
        if id(quote) in objects:
            _cache_counts['object_hit'] += 1
            return _original_buckets(game, state, quote)
        before = len(shapes)
        result = _original_buckets(game, state, quote)
        _cache_counts['new_shape' if len(shapes)>before else 'equivalent_shape'] += 1
        _cache_counts['peak_objects'] = max(len(objects), _cache_counts['peak_objects'])
        _cache_counts['peak_shapes'] = max(len(shapes), _cache_counts['peak_shapes'])
        return result
    _travel._planning_forecasts = _count_bucket
_gc_before = len(gc.get_objects())
_alloc_before = sys.getallocatedblocks() if hasattr(sys, 'getallocatedblocks') else None
_parent_read = _read
def _read():
    report = _parent_read()
    report['prep_lines'] = {f'{_codes[code]}:{line}': [n, sec * 1000]
                            for (code, line), (n, sec) in _lines.items()}
    report['lru'] = {name: dict(hits=end.hits-start.hits, misses=end.misses-start.misses,
                                evictions=start.currsize+(end.misses-start.misses)-end.currsize,
                                start=start.currsize, end=end.currsize, limit=end.maxsize)
                     for name, (fn, start) in _caches.items() for end in [fn.cache_info()]}
    report['tracked_objects_before_after'] = [_gc_before, len(gc.get_objects())]
    report['allocated_blocks_before'] = _alloc_before
    report['gc_by_innermost_watched_function'] = dict(_gc_by_owner)
    report['planning_bucket_counts'] = dict(_cache_counts)
    return report
