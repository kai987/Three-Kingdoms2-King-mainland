"""Append to observer-runtime-hooks.py in a diagnostic worker only."""
from collections import Counter
from remake import faction_economy as _econ, transport_offer_cache as _offers, winter_forecast as _forecasts

_counters = Counter()
for _cls, _names in [
        (_econ.Forecast, ('for_plan','for_batch')),
        (_offers.CityOfferCache, ('after_order','clear')),
        (_forecasts, ('_projection_inputs','_estimate_uncached')),
        (_econ, ('capacity','discard_prices'))]:
    for _method in _names:
        if hasattr(_cls,_method):
            _watch(_cls.__name__+'.'+_method,getattr(_cls,_method))
if hasattr(_econ,'_PlanInputs'):
    for _method in ('__init__','basis'):
        _watch('_PlanInputs.'+_method,getattr(_econ._PlanInputs,_method))
if 'remake.supply_batch' in sys.modules:
    _batch = sys.modules['remake.supply_batch'].RouteBatch
else:
    try:
        from remake.supply_batch import RouteBatch as _batch
    except ImportError:
        _batch = None
if _batch is not None:
    for _method in ('__init__','choices','outlook','cargo_limit','nominal','trip','shipment'):
        _watch('RouteBatch.'+_method,getattr(_batch,_method))

_refresh = _offers.CityOfferCache.refresh
_after = _offers.CityOfferCache.after_order
_numerical = _econ._forecast_batch


def _changes(book,*args,**kwargs):
    before = len(book.lanes)
    result = _refresh(book,*args,**kwargs)
    _counters['lanes_before_refresh'] += before
    _counters['dropped_at_refresh'] += before-len(book.lanes)
    return result


def _debit(book,order,success):
    before = len(book.lanes)
    result = _after(book,order,success)
    _counters['dropped_at_order'] += before-len(book.lanes)
    _counters['orders' if success else 'failures'] += 1
    return result


def _requests(game,state,jobs,turns):
    _counters['forecast_rows'] += len(jobs)
    caller = sys._getframe(2)
    name = caller.f_globals['__name__'].split('.')[-1]+'.'+caller.f_code.co_name
    phase = 'ai' if _stack and _stack[-1][3] else 'other'
    _counters[phase+'_rows'] += len(jobs)
    _counters[phase+'_plans'] += 1
    _counters[phase+'/'+name] += len(jobs)
    return _numerical(game,state,jobs,turns)


_offers.CityOfferCache.refresh = _changes
_offers.CityOfferCache.after_order = _debit
_econ._forecast_batch = _requests


def start_probe():
    global _route_start, _meal_start
    _read()
    for container in (_gc_runs,_abi_counts,_phase_ms,_abi_json_seconds,_counters):
        container.clear()
    _route_start = _forecasts._route.cache_info()
    _meal_start = _forecasts._profile.cache_info()


def stop_probe():
    end = _forecasts._route.cache_info()
    meal = _forecasts._profile.cache_info()
    info = _read()
    gc_runs = info.pop('gc_overlapping')
    transfers = info.pop('abi_request_response_characters')
    info.update(counts=dict(_counters), seasonal=dict(
        hits=end.hits-_route_start.hits, misses=end.misses-_route_start.misses,
        start=_route_start.currsize, end=end.currsize, maxsize=end.maxsize),
        meals=dict(hits=meal.hits-_meal_start.hits, misses=meal.misses-_meal_start.misses,
                   start=_meal_start.currsize, end=meal.currsize, maxsize=meal.maxsize),
        collections=len(gc_runs), gc_ms=sum(r[2] for r in gc_runs),
        objects_collected=sum(r[1] for r in gc_runs),
        calls=len(transfers), input_chars=sum(r[0] for r in transfers),
        output_chars=sum(r[1] for r in transfers))
    return json.dumps(info)
