"""Operation counts in an isolated worker. No clocks or game-state changes."""
from collections import Counter
from functools import cached_property
import json
import sys
from remake.transport_candidates import Pass
from remake.transport_demands import Demand
from remake import transport_coordination as scheduler
from remake import transport_offer_cache as cache
from remake import supply_sources

stats = Counter()
pages = []
active = []
def count(obj, name, label):
    original = getattr(obj,name)
    def measured(*args, **kwargs):
        stats[label] += 1
        return original(*args, **kwargs)
    setattr(obj,name,measured)

for obj, name, label in [
    (Demand, '__eq__', 'demand_comparisons'),
    (Pass, 'next_plan', 'plan_resets'),
    (Pass, 'build', 'pages'),
    (cache.CityOfferCache, 'refresh', 'refreshes'),
    (supply_sources, 'route_book', 'book_lookups'),
    (scheduler, '_run_recovery', 'recovery_phases'),
    (scheduler, '_discover', 'discoveries'),
]:
    count(obj,name,label)

descriptor = Demand.key
make_key = descriptor.func if isinstance(descriptor,cached_property) else descriptor.fget
def measured_key(row):
    stats['formatted_keys'] += 1
    return make_key(row)
if isinstance(descriptor,cached_property):
    Demand.key = cached_property(measured_key)
    Demand.key.__set_name__(Demand,'key')
else:
    Demand.key = property(measured_key)

update = Counter.update
def measured_update(self, *args, **kwargs):
    if active and sys._getframe(1).f_code.co_name == '_city_offer_page' and args and args[0]:
        stats['page_counter_updates'] += 1
    return update(self,*args,**kwargs)
Counter.update = measured_update

page, routes = Pass._city_offer_page, Pass._city_routes
def price(self, batch, plan, *, sources=None):
    if active and sources is not None:
        active[-1].update({d.target:len(sources) for d in batch})
        stats['fresh_groups'] += 1
    yield from routes(self,batch,plan,sources=sources)

def observed(self, demands, plan):
    targets = dict.fromkeys(d.target for d in demands if d.kind not in ('march','convoy','transshipment'))
    missing = {}
    active.append(missing)
    n = len(plan.budgets)
    try:
        yield from page(self,demands,plan)
    finally:
        active.pop()
        if self.city_offers is not None:
            pages.append([n,[missing.get(city,0) for city in targets]])
            if not targets:
                stats['no_city_targets'] += 1
            for target in targets:
                m = missing.get(target,0)
                stats['fresh_pairs'] += m
                stats['reused_pairs'] += n-m
                stats['unchanged' if not m else 'all_fresh' if m==n else 'partial'] += 1
Pass._city_routes = price
Pass._city_offer_page = observed

def start_probe():
    stats.clear()
    pages.clear()

def stop_probe():
    return json.dumps(dict(counts=stats, pages=pages))

if hasattr(cache.CityOfferCache, '_read_block'):
    read_block = cache.CityOfferCache._read_block
    def read_sources(self, sources, demand, gates, missing):
        stats['block_visits'] += 1
        stats['lane_reads'] += len(sources)
        return read_block(self, sources, demand, gates, missing)
    cache.CityOfferCache._read_block = read_sources
