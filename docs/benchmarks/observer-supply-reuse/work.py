"""Disposable Pyodide worker. Count executed work without changing return values."""
from collections import Counter
from functools import wraps
import json, sys
from remake import (domestic, escort_planning, grain_dispatch, granary_planning,
                    logistics, regional_procurement, supply_sources, transport_capacity,
                    transport_candidates, travel, winter_forecast as wf, winter_travel as wt)

counts = Counter()
seen = set()

def track(label, value):
    counts[label] += 1
    seen.add((label, value))

def counter(obj, key, label):
    original = getattr(obj,key)
    @wraps(original)
    def wrapped(*args,**kw):
        counts[label] += 1
        return original(*args, **kw)
    setattr(obj,key,staticmethod(wrapped) if key == "_quote" else wrapped)

for obj,key in [
    (domestic,'officers_reserved_for_duty'), (escort_planning,'assigned_to_war'),
    (grain_dispatch,'_donors'), (granary_planning.Network,'_donor'),
    (granary_planning.Network,'_eligible'), (regional_procurement,'_entity'),
    (regional_procurement.Planner,'_source_offer'), (logistics,'_eligible'),
    (logistics,'escort_defence'), (logistics,'_permitted_route'),
    (transport_capacity,'dispatch_blocker'),(supply_sources.SupplySources,'__init__'),
    (transport_candidates.Pass,'_search_routes'),(travel.TravelCampaign,'_python_route_graph'),
    (travel.TravelCampaign,'_quote'),(wt,'_planning_forecasts'),
    (wf,'_project'),(wf,'_legs'),(wf,'_estimate_uncached'),(wf,'_rates')]:
    counter(obj,key,obj.__name__.split('.')[-1]+'.'+key)

parts = wt._parts_for_leg
def leg_parts(game, leg):
    track('read_leg_object',id(leg))
    result = parts(game, leg)
    track('physical_parts', (leg['from'],leg['to'],leg['days'],result))
    return result
wt._parts_for_leg = leg_parts

safe_options = logistics._safe_options
def options(game,state,source,target,policy,**kw):
    track('safe_options', (source.id,target.id,policy['allow_sea'],policy['allow_special']))
    return safe_options(game,state,source,target,policy,**kw)
logistics._safe_options = options

rates = wf._normal_rates
def normal(flags,mode,region,reach,slot,conservative):
    rate = rates(flags,mode,region,reach,slot,conservative)
    f = sys._getframe(1)
    if f.f_code.co_name == '_project':
        scope = f.f_locals
        ahead = scope['ahead']
        offset = scope['elapsed'] % wf.DAY
        early = ahead < wf.VISIBLE_DAYS
        track('normal_rate', (flags, mode, region, reach, slot, conservative))
        counts['visible' if early else 'later'] += 1
        if rate.frozen == 0: counts['unfrozen'] += 1
        if early and (reach in scope['ice'] or scope['visible'][region][0][ahead] or
                      (ahead < 2 and scope['visible'][region][1])):
            counts['conditional'] += 1
        track('step_input', (scope['remain'],offset,mode,region,reach,flags,scope['ordinal'],
              ahead,conservative,scope['visible'].get(region),scope['ice'].get(reach)))
    return rate
wf._normal_rates = normal

def cache_counts():
    result = {}
    for obj, name in [(wf, '_normal_step'), (wt, '_clipped_parts'), (wf, '_rates')]:
        fn = getattr(obj, name, None)
        if name == '_rates':
            fn = fn.__wrapped__
        if hasattr(fn, 'cache_info'):
            info = fn.cache_info()
            result[name] = (info.hits, info.misses)
    return result

def start_probe():
    global before
    before = cache_counts()
    counts.clear()
    seen.clear()

def stop_probe():
    data = dict(counts=counts,distinct=Counter(label for label,_ in seen))
    if before:
        data['memo'] = {name:[hits-before[name][0], misses-before[name][1]]
                        for name,(hits,misses) in cache_counts().items()}
    return json.dumps(data)
