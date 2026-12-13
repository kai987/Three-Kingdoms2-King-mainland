"""Disposable worker counters. No payloads, timings or campaign writes."""
from collections import Counter
import json
from functools import cached_property
from remake import strategic_ai, staging_supply, military_budget, army_ration_budget
from remake import supply_sources, logistics_rules, transport_demands, transport_candidates
from remake import winter_weather, winter_travel, winter_agriculture, historical_campaigns
from remake import node_refill, travel, city_economy, logistics, faction_economy
from remake import grain_dispatch, winter_forecast, command_books, regional_procurement
from remake import market_pricing, transport_capacity, granary_planning
from remake import campaign

class Work:
    def __init__(self):
        self.active = False
        self.counts = Counter()
        self.uses = {}
        for obj, name in [
            (strategic_ai.StrategicAI, 'provisioned'), (staging_supply, 'assess'),
            (army_ration_budget, 'plan'), (army_ration_budget, 'segment'),
            (army_ration_budget, '_quote_segment'), (node_refill.Protection, 'allowance'),
            (staging_supply, 'exportable'), (winter_weather, '_movement'),
            (strategic_ai.StrategicAI, 'army'), (strategic_ai.StrategicAI,'threat'),
            (strategic_ai.StrategicAI, 'defenders'), (strategic_ai.StrategicAI,'available'),
            (travel.TravelCampaign, '_march_ids'), (historical_campaigns,'allied'),
            (supply_sources.SupplySources, 'lightest'), (logistics,'escort_defence'),
            (logistics,'_eligible'),(logistics,'_safe_options'), (logistics,'_fronts'),
            (transport_candidates.Pass,'build'), (transport_candidates.Pass,'trip'),
            (transport_candidates.Pass, 'next_plan'), (grain_dispatch, '_donors'),
            (transport_demands.Demand,'__eq__'), (command_books,'can_spend'),
            (regional_procurement.Planner,'_source_offer'), (market_pricing,'snapshot'),
            (transport_capacity,'dispatch_blocker'),(granary_planning.Network,'_eligible'),
            (faction_economy,'plan'),(faction_economy,'_forecast_batch'), (faction_economy,'_monthly_schedule'),
            (military_budget,'_staffed_budget'),(military_budget,'budgets'),
            (winter_agriculture,'multiplier'), (winter_agriculture,'planning_multiplier'),
            (city_economy,'monthly_income'),(city_economy,'production_basis'),
            (winter_travel,'_planning_forecasts'), (winter_travel,'_parts_for_leg'),
            (logistics_rules,'_build_plan'),(logistics_rules,'leg_parts'),(logistics_rules,'cargo_loss'),
            (winter_forecast,'_estimate_uncached'), (winter_forecast,'_project')]:
            self.wrap(obj,name)
        self.wrap(campaign.Campaign,'_ai',True)
        prop=transport_demands.Demand.key
        if isinstance(prop,property):
            def key(obj):
                if self.active:self.counts['Demand.key'] += 1
                return prop.fget(obj)
            transport_demands.Demand.key=property(key)
        elif isinstance(prop,cached_property):
            def key(obj):
                if self.active:self.counts['Demand.key'] += 1
                return prop.func(obj)
            counted=cached_property(key)
            counted.__set_name__(transport_demands.Demand,'key')
            transport_demands.Demand.key=counted
        else:
            raise RuntimeError("Unknown demand descriptor")

    def wrap(self, obj, name, entry=False):
        fn=getattr(obj,name)
        label=obj.__name__.split('.')[-1]+'.'+name
        def call(*a, **kw):
            if entry:
                self.active=True
                try:return fn(*a,**kw)
                finally:self.active=False
            if self.active:
                self.counts[label]+=1
                if name=='assess':
                    q=a[4]
                    self.uses.setdefault('staging_paths',set()).add(tuple((r['id'],r['from'],r['days']) for r in q['routes']))
                elif name=='_monthly_schedule':
                    self.uses.setdefault('schedule_cities',set()).add(a[2].id)
                elif name=='_staffed_budget':
                    self.uses.setdefault('budget_cities',set()).add(a[1].id)
                elif name=='allied':
                    self.uses.setdefault('alliance_pairs',set()).add((a[1],a[2]))
                elif name=='_parts_for_leg':
                    leg=a[1]
                    self.uses.setdefault('directed_parts',set()).add((leg['id'],leg['from'],leg['to'],leg['days'],leg.get('water_days'),leg.get('embark_days')))
            return fn(*a,**kw)
        setattr(obj,name,call)

_meter=Work()
def start_probe():
    _meter.counts.clear()
    _meter.uses.clear()
def stop_probe():
    return json.dumps(dict(counts=_meter.counts, distinct={k:len(s) for k,s in _meter.uses.items()}))
