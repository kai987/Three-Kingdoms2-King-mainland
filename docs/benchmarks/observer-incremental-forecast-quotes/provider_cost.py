"""Exclusive time, including unsuccessful service calls and mixed-channel cache overhead."""
from collections import Counter
from functools import wraps
from time import perf_counter
from remake import transport_coordination as tc, transport_candidates as bids, faction_economy as fe
from remake import grain_dispatch, granary_planning, regional_market, logistics, supply_sources, transport_capacity
from remake.transport_offer_cache import CityOfferCache


class RecoveryProfile:
    def __init__(self):
        self.reset()
        run=tc._run_recovery
        @wraps(run)
        def phase(g,s,o,p):
            self.owner=o;self.phase=p;self.gen=0
            try:return run(g,s,o,p)
            finally:self.row=None;self.phase=None
        tc._run_recovery=phase
        plan=fe.plan
        @wraps(plan)
        def generation(*a,**kw):
            if self.phase is not None and kw.get('economy_memo') is not None:
                self.gen+=1
                self.row=dict(owner=self.owner,phase=self.phase,generation=self.gen,ms=Counter(),calls=Counter(),safe_by_parent=Counter())
                self.rows.append(self.row)
            return plan(*a,**kw)
        fe.plan=generation
        for obj,name,label in (
          (bids.Pass,'build','page_and_ranking'),(CityOfferCache,'refresh','lane_validation'),
          (grain_dispatch,'_options','ordinary.options'),(grain_dispatch,'_donors','ordinary.donors'),
          (bids.Pass,'_ordinary','ordinary.cargo'),(granary_planning.Network,'collect','granary.collect'),
          (granary_planning.Network,'__init__','granary.setup'),(granary_planning.Network,'city_profile','granary.city_profile'),
          (bids.Pass,'_granary_quote','granary.price'),(regional_market.Planner,'prepare_page','regional.prepare'),
          (regional_market.Planner,'__init__','regional.setup'),(regional_market.Planner,'options','regional.options'),
          (bids.Pass,'_market','local.quote'),(bids.Pass,'_market_route','channel_cargo'),(bids.Pass,'_usable','usable'),
          (supply_sources.SupplySources,'__init__','source_eligibility'),(logistics,'_safe_options','route_eligibility'),
          (transport_capacity,'loading','capacity'),(bids.Pass,'trip','trip'),
          (bids.Pass,'_city_routes','fresh_iteration'),(bids.Pass,'_city_offer_page','lane_iteration')):
            self.wrap(obj,name,label,name in ('_city_routes','_city_offer_page'))

    def reset(self):self.phase=None;self.row=None;self.rows=[];self.stack=[]
    def measure(self,key,fn,*a,**kw):
        if self.row is None:return fn(*a,**kw)
        if key=='route_eligibility' and self.stack:self.row['safe_by_parent'][self.stack[-1][0]]+=1
        frame=[key,0.];self.stack.append(frame);start=perf_counter()
        try:return fn(*a,**kw)
        finally:
            elapsed=(perf_counter()-start)*1000
            self.stack.pop()
            if self.stack:self.stack[-1][1]+=elapsed
            self.row['ms'][key]+=elapsed-frame[1]
            self.row['calls'][key]+=1
    def wrap(self,obj,name,label,generator):
        fn=getattr(obj,name)
        if generator:
            @wraps(fn)
            def invoke(*a,**kw):
                stream=fn(*a,**kw)
                while True:
                    try:row=self.measure(label,next,stream)
                    except StopIteration:break
                    yield row
        else:
            @wraps(fn)
            def invoke(*a,**kw):
                key=kw['channel']+'.cargo' if label=='channel_cargo' else label
                return self.measure(key,fn,*a,**kw)
        setattr(obj,name,invoke)
    def finish(self):return dict(generations=self.rows)
