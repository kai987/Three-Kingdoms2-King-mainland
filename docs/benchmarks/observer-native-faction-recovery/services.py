"""Second diagnostic, split live quote services from transferable orchestration."""
from functools import wraps
from collections import Counter
from time import perf_counter
from remake import logistics, winter_travel, strategic_granary, supply_sources
from remake import regional_market, granary_planning, grain_dispatch
from remake import transport_candidates as candidates, transport_offer_cache
from remake import transport_coordination as coord, transport_allocation
from remake import faction_economy, military_budget, granary_demand, facilities


class RecoveryProfile:
    def __init__(self):
        self.reset()
        original = coord._run_recovery
        @wraps(original)
        def phase(game,state,owner,stage):
            costs=Counter()
            self.current=costs
            begin=perf_counter()
            try:
                return original(game,state,owner,stage)
            finally:
                self.phases.append(dict(owner=owner,phase=stage,ms=costs,inclusive=(perf_counter()-begin)*1000))
                self.current=None
        coord._run_recovery=phase
        for obj,name,label in (
            (faction_economy,'plan','plan'),(coord,'_commit','commit'),(coord,'_discover','discover'),
            (candidates.Pass,'build','build'),(coord,'_timers','timers'),
            (coord,'select','select'),(candidates,'_alternatives','diversity'),
            (supply_sources,'route_book','route_book'),
            (transport_offer_cache.CityOfferCache,'refresh','dependencies'),
            (grain_dispatch,'_donors','donors'),(grain_dispatch,'_options','ordinary_options'),
            (granary_planning.Network,'__init__','granary_setup'),(granary_planning.Network,'collect','granary_collect'),
            (regional_market.Planner,'__init__','market_setup'),(regional_market.Planner,'options','regional_options'),
            (regional_market.Planner,'prepare_page','regional_prepare'),
            (supply_sources.SupplySources,'__init__','source_setup'),
            (candidates.Pass,'trip','trip'),(candidates.Pass,'_granary_quote','granary_quote'),
            (candidates.Pass,'_ordinary','ordinary_cargo'),(candidates.Pass,'_market','local_quote'),
            (candidates.Pass,'_market_route','market_cargo'),(candidates.Pass,'_usable','usable'),
            (candidates.Pass,'_followup_quote','followup'),(candidates,'order','rank'),
        ):
            self.wrap(obj,name,label)

    def reset(self):
        self.phases=[]
        self.current=None
        self.stack=[]

    def wrap(self,obj,name,label):
        fn=getattr(obj,name)
        @wraps(fn)
        def measured(*a,**kw):
            if self.current is None:return fn(*a,**kw)
            self.stack.append(0.)
            t=perf_counter()
            try:return fn(*a,**kw)
            finally:
                ms=(perf_counter()-t)*1000
                self.current[label]+=ms-self.stack.pop()
                if self.stack:self.stack[-1]+=ms
        setattr(obj,name,measured)

    def finish(self):
        return dict(phases=self.phases)
