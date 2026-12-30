"""Diagnostic-only exclusive timing inside live scheduler pages."""
from collections import Counter
from contextlib import contextmanager
import gc
from inspect import isgeneratorfunction
import json
from time import perf_counter
from js import self as worker
from remake import army_relief, grain_dispatch, granary_planning, logistics
from remake import logistics_rules, regional_procurement, supply_sources, transport_capacity
from remake import transport_candidates, winter_forecast, winter_transport, winter_travel

times, calls = Counter(), Counter()
batches, stack = [], []
gc_elapsed = 0
gc_start = None
sizes = []
coverage = Counter()
def gc_sample(phase, info):
    global gc_start, gc_elapsed
    if phase == 'start':
        gc_start = perf_counter()
    elif gc_start is not None:
        gc_elapsed += perf_counter() - gc_start
        gc_start = None
gc.callbacks.append(gc_sample)

@contextmanager
def span(label):
    start = perf_counter()
    stack.append(0.)
    try:
        yield
    finally:
        elapsed = perf_counter() - start
        times[label] += elapsed - stack.pop()
        calls[label] += 1
        if stack:
            stack[-1] += elapsed

def measure(obj, name, label):
    original = getattr(obj, name)
    if isgeneratorfunction(original):
        def measured(*args, **kwargs):
            iterator = original(*args, **kwargs)
            if not stack:
                yield from iterator
                return
            count = 0
            candidate_record_bytes = 0
            try:
                while True:
                    with span(label):
                        try:
                            result = next(iterator)
                        except StopIteration:
                            break
                    count += 1
                    if _quote_size and name == '_city_routes':
                        from sys import getsizeof
                        candidate_record_bytes += getsizeof(result) + getsizeof(vars(result))
                    yield result
            finally:
                iterator.close()
            if name == '_city_routes':
                sources = kwargs.get('sources')
                batches.append([len(args[1]), None if sources is None else len(sources), count])
                if _quote_size:
                    sizes.append(dict(output_candidates=count,shallow_candidate_bytes=candidate_record_bytes))
    else:
        def measured(*args, **kwargs):
            if not stack:
                return original(*args, **kwargs)
            bucket = label
            if name in ('estimate', '_estimate_uncached'):
                direction = 'dated' if kwargs.get('start_in', 0) else 'current'
                bound = 'conservative' if kwargs.get('conservative') else 'expected'
                bucket = f'{label}/{direction}/{bound}'
            elif name == '_project':
                bucket = label + ('/conservative' if args[6] else '/expected')
            if name == '_search_routes':
                worker.insideRouteQuery = True
                try:
                    with span(bucket):
                        return original(*args, **kwargs)
                finally:
                    worker.insideRouteQuery = False
            with span(bucket):
                return original(*args, **kwargs)
    setattr(obj, name, measured)

for obj, label, names in (
    (transport_candidates.Pass,'fresh lane orchestration',('_city_routes',)),
    (transport_candidates.Pass,'lane cache and page assembly',('_city_offer_page',)),
    (transport_candidates.Pass,'construct or qualify candidate',('_ordinary','_usable','_market','_market_route','_granary_quote')),
    (transport_candidates.Pass,'paired trip and dated return',('trip',)),
    (transport_candidates.Pass,'route search and preparation',('_search_routes',)),
    (logistics,'legal route alternatives',('_safe_options',)),
    (grain_dispatch,'source personnel and policy',('_donors',)),
    (granary_planning.Network,'source personnel and policy',('_donor',)),
    (regional_procurement.Planner,'source personnel and policy',('_source_offer','prepare_page')),
    (supply_sources.SupplySources,'source personnel and policy',('__init__',)),
    (grain_dispatch,'ordinary quote assembly',('_options',)),
    (granary_planning.Network,'granary quote assembly',('collect','shipment')),
    (regional_procurement.Planner,'regional quote assembly',('options',)),
    (regional_procurement,'published market meal',('_meal',)),
    (logistics,'escort provisions',('escort_rations',)),
    (winter_transport,'escort provisions',('seasonal_meals',)),
    (winter_travel,'published checkpoints and traversal',('_checkpoint_cost','_forecast_uncached')),
    (winter_forecast,'physical input construction',('_legs','_estimate_uncached')),
    (winter_forecast,'seasonal projection',('_project',)),
    (winter_forecast,'seasonal lookup',('estimate',)),
    (winter_travel,'route shape lookup',('_planning_forecasts',)),
    (transport_capacity,'physical capacity',('physical','loading')),
    (logistics_rules,'cargo sizing',('minimum_shipment',)),
    (logistics,'cargo delivery',('projected_grain',)),
    (winter_forecast,'cargo delivery',('net_cargo',)),
    (transport_candidates.Pass,'military and relay offers',('_relief','_transshipment')),
):
    for name in names:
        measure(obj, name, label)

try:
    import remake.supply_itinerary as supply_itinerary
except ModuleNotFoundError:
    supply_itinerary = None
if supply_itinerary is not None:
    for name, label in [('itinerary','assemble whole route'), ('leg','price cleared physical segments'),
                        ('through','certify climate interval')]:
        measure(supply_itinerary.Window,name,label)
    if _quote_size:
        import sys
        allocation = Counter()
        real_facts = supply_itinerary.facts
        def counted(game,state,route,quotes):
            new = 'clear_itinerary' not in quotes
            value = real_facts(game,state,route,quotes)
            window = supply_itinerary._active.get()
            if window is not None:
                allocation['max_zones'] = max(allocation['max_zones'],len(window.zones))
                allocation['max_legs'] = max(allocation['max_legs'],len(window.legs))
                if new:
                    allocation['route_inputs'] += 1
                    allocation['input_json_bytes_if_copied'] += len(json.dumps(route,separators=(',',':')).encode())
                    if value is not None:
                        allocation['new_certificates'] += 1
                        allocation['certificate_dict_bytes_shallow'] += sys.getsizeof(value[1])
                caller = sys._getframe(1)
                if value is None:
                    coverage[caller.f_code.co_name+'/scalar'] += 1
                elif caller.f_locals.get('start_in',0) >= value[0]:
                    coverage[caller.f_code.co_name+'/dated scalar'] += 1
                else:
                    coverage[caller.f_code.co_name+'/certified'] += 1
            return value
        supply_itinerary.facts = counted

build_page = transport_candidates.Pass.build
def measured_page(*args, **kwargs):
    worker.insideSupplyPage = True
    try:
        with span('rank, prune and assemble page'):
            return build_page(*args, **kwargs)
    finally:
        worker.insideSupplyPage = False
transport_candidates.Pass.build = measured_page

def _read():
    return dict(functions={}, owners_ms={}, exclusive_ms={k:v*1000 for k,v in times.items()},
                calls=dict(calls), batches=batches, overlapping_turn_gc_ms=gc_elapsed*1000,
                output_sizes=sizes,coverage=dict(coverage),allocation=dict(globals().get('allocation', {})))
