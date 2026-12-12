"""Count repeated work in disposable diagnostic workers only."""
from collections import Counter
import json
from functools import wraps
from remake import (army_ration_budget as army, city_economy, faction_economy,
                    military_budget, logistics_rules as rules, logistics, regional_procurement,
                    strategic_ai, transport_candidates, winter_agriculture, winter_forecast as wf,
                    winter_travel as wt)

counts = Counter()
unique = set()
def track(key, value):
    counts[key] += 1
    unique.add((key,value))

def watch(obj,name):
    original = getattr(obj,name)
    key = obj.__name__.split('.')[-1]+'.'+name
    @wraps(original)
    def wrapper(*args,**kw):
        counts[key] += 1
        return original(*args,**kw)
    setattr(obj,name,wrapper)

for module,names in [
    (wt,'_parts_for_leg _checkpoint_cost _forecast_uncached medium _planning_forecasts'),
    (wf,'_legs _estimate_uncached _project _normal_rates'),
    (army,'plan segment _quote_segment'), (transport_candidates.Pass,'trip _search_routes'),
    (logistics,'projected_grain _safe_options'),(rules,'cargo_loss _apply_weights'),
    (city_economy,'monthly_income production_basis'),
    (winter_agriculture,'multiplier planning_multiplier'),
    (regional_procurement,'_meal _meal_terms'),(military_budget,'budgets _staffed_budget'),
    (faction_economy,'plan _monthly_schedule _forecast_months'),
    (strategic_ai.StrategicAI,'provisioned')]:
    for name in names.split():
        watch(module,name)

original = wt._planning_forecasts
def planning(game,state,quote):
    w = wt._quote_window.get()
    first = w and w[0] is game and w[1] is state and id(quote) not in w[2] and quote.get('routes')
    result = original(game,state,quote)
    if result is not None:
        track('physical_requests',id(result))
        if first:
            counts['quotes_registered'] += 1
            for leg in quote['routes']:
                shape = (leg['id'],leg['from'],leg['to'],leg['days'],leg.get('water_days'),leg.get('embark_days'),
                         tuple(row['reach_id'] for row in leg.get('river_segments',())))
                track('shape_reads',shape)
    else:
        counts['unscoped_requests'] += 1
    return result
wt._planning_forecasts = planning
project = wf._project
def projection(legs,ordinal,start,flags,visible,ice,conservative,*,meals=None):
    for sections,rest in legs:
        track('legs', (sections,rest))
        track('leg_dates', (sections,rest,start,conservative,meals is not None))
    return project(legs,ordinal,start,flags,visible,ice,conservative,meals=meals)
wf._project = projection
schedule = faction_economy._monthly_schedule
def calendar(game,state,city,row,turns,next_income,cache,**kw):
    region=winter_agriculture.region_for(game,city.id)
    track('regional_calendars',(region, state.year, state.month, state.day, turns))
    return schedule(game,state,city,row,turns,next_income,cache,**kw)
faction_economy._monthly_schedule = calendar

def start_probe():
    counts.clear()
    unique.clear()

def stop_probe():
    return json.dumps(dict(counts=counts,distinct=Counter(name for name,_ in unique)))
