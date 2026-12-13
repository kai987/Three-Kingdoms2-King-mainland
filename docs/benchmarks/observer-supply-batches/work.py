"""Measure real candidate batches and hash every fresh offer in a disposable worker."""
from collections import Counter
from hashlib import sha256
import json
from remake import transport_candidates as candidates, transport_capacity as capacity
from remake import granary_planning as granary, regional_procurement as market
from remake import logistics, logistics_rules as rules, winter_travel as travel, winter_forecast as outlook

groups = []
costs = {'wide': Counter(), 'small': Counter()}
scope = None


def track(obj, name):
    original = getattr(obj, name)
    label = obj.__name__.split('.')[-1] + '.' + name
    def counted(*args, **kwargs):
        if scope is not None:
            counts, seen = scope
            counts[label] += 1
            if name == '_safe_options':
                policy = args[4]
                seen['directed'].add((args[2].id, args[3].id, policy['allow_sea'], policy['allow_special']))
            elif name == 'physical':
                seen['capacity'].add(id(args[2]))
            elif name == 'trip':
                seen['trips'].add((id(args[1]), id(args[2]), tuple(args[3]), kwargs['strict']))
            elif name == '_estimate_uncached':
                legs = args[2]['routes']
                counts['seasonal_legs'] += len(legs)
                seen['legs'].update((r['id'], r['from'], r['to'], r['days'],
                                     r.get('water_days'), r.get('embark_days')) for r in legs)
        return original(*args, **kwargs)
    setattr(obj, name, counted)


for module, names in [
    (logistics, ('_eligible', '_safe_options', 'escort_rations', 'projected_grain')),
    (market.Planner, ('_source_offer','options')), (market, ('_meal',)),
    (granary.Network, ('_eligible', 'shipment')), (capacity, ('physical','loading')),
    (rules, ('leg_parts','minimum_shipment','_apply_weights')),
    (travel, ('_planning_forecasts','_parts_for_leg','estimate_cargo')),
    (outlook, ('_project','_estimate_uncached','estimate','_legs')),
    (candidates.Pass, ('trip','_ordinary','_search_routes'))]:
    for method in names:
        track(module, method)

original_routes = candidates.Pass._city_routes


def measure(op, demands, plan, *, sources=None):
    global scope
    width = len(sources) if sources is not None else len(plan.budgets)
    counts = costs['wide' if width > 2 else 'small']
    seen = {k:set() for k in ('directed','capacity','trips','legs')}
    signatures = sha256()
    channels = Counter()
    try:
        scope = counts, seen
        for row in original_routes(op, demands, plan, sources=sources):
            scope = None
            channels[row.channel] += 1
            signatures.update(repr(row).encode())
            yield row
            scope = counts, seen
    finally:
        scope = None
    for name, items in seen.items():
        counts['unique_'+name] += len(items)
    groups.append([width,len(demands),channels,signatures.hexdigest()])


candidates.Pass._city_routes = measure


def start_probe():
    groups.clear()
    for data in costs.values():
        data.clear()


def stop_probe():
    return json.dumps(dict(groups=groups, **costs))
