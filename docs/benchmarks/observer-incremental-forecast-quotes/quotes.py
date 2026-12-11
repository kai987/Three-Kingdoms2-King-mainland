"""Trace real lane misses, provider time, qualified service data and actual cache hits."""
from collections import Counter, defaultdict
from dataclasses import fields
from functools import wraps
from inspect import getsource
from time import perf_counter
from remake import transport_candidates as bids, transport_coordination as tc, faction_economy
from remake import grain_dispatch, granary_planning, regional_market, transport_capacity
from remake import grain_market, command_books, supply_sources, winter_travel
from remake.transport_offer_cache import CityOfferCache


class RecoveryProfile:
    def __init__(self):
        self.reset()
        self.patch(tc,'_run_recovery',self.phase)
        self.patch(faction_economy,'plan',self.plan)
        self.patch(CityOfferCache,'refresh',self.refresh)
        self.patch(bids.Pass,'_city_routes',self.fresh)
        self.patch(bids.Pass,'trip',self.trip)
        self.patch(supply_sources,'route_book',self.route_book)
        scope=bids.__dict__
        s=getsource(bids.Pass._city_offer_page)
        from textwrap import dedent
        s=dedent(s)
        s=s.replace('                missing.append(source)','                missing.append(source)') # indentation follows dedent
        import re
        s,n=re.subn(r'(?m)^( +)missing.append\(source\)',r'\1_quote_witness.miss(self,source,target,demand,entry,gates)\n\1missing.append(source)',s);assert n==1
        s,n=re.subn(r'(?m)^( +)rows, reasons = entry\[2:\]',r'\1_quote_witness.hit(entry[2])\n\1rows, reasons = entry[2:]',s);assert n==1
        scope['_quote_witness']=self
        exec(compile(s,'<lane-probe>','exec'),scope)
        bids.Pass._city_offer_page=scope.pop('_city_offer_page')
        for obj,name,channel in ((grain_dispatch,'_donors','ordinary.donors'),(grain_dispatch,'_options','ordinary.options'),
             (granary_planning.Network,'__init__','granary.setup'),(granary_planning.Network,'collect','granary.collect'),
             (regional_market.Planner,'__init__','regional.setup'),(regional_market.Planner,'prepare_page','regional.prepare'),
             (regional_market.Planner,'options','regional.options'),(bids.Pass,'_granary_quote','granary.price'),
             (bids.Pass,'_ordinary','ordinary.price'),(bids.Pass,'_market','local.quote'),
             (bids.Pass,'_market_route','channel_cargo'),(bids.Pass,'_usable','economic_filter'),
             (supply_sources.SupplySources,'__init__','shared.sources')):
            self.patch(obj,name,lambda f,channel=channel:self.timed(f,channel))

    def patch(self,obj,name,make):
        f=getattr(obj,name);setattr(obj,name,wraps(f)(make(f)))
    def reset(self):
        self.rows=[];self.current=None;self.stack=[]
    def phase(self,f):
        def run(g,s,o,p):
            self.owner=o;self.stage=p;self.gen=0;self.invalid={};self.misses={}
            self.ever=set();self.prev_quotes={};self.snapshots={};self.trip_rows={};self.book=None
            try:return f(g,s,o,p)
            finally:self.current=None
        return run
    def plan(self,f):
        def run(*args,**kw):
            result=f(*args,**kw)
            if kw.get('economy_memo') is not None:
                self.gen+=1
                self.current=dict(owner=self.owner,phase=self.stage,generation=self.gen,ms=Counter(),calls=Counter(),
                                  reused=Counter(),fresh=[],trip_hits=0,trip_misses=0,invalidations=Counter())
                self.rows.append(self.current)
            return result
        return run
    def timed(self,f,label):
        def run(*a,**kw):
            if self.current is None:return f(*a,**kw)
            key=kw.get('channel',label)+'.cargo' if label=='channel_cargo' else label
            self.stack.append(0.)
            t=perf_counter()
            try:return f(*a,**kw)
            finally:
                elapsed=(perf_counter()-t)*1000
                self.current['ms'][key]+=elapsed-self.stack.pop()
                self.current['calls'][key]+=1
                if self.stack:self.stack[-1]+=elapsed
        return run
    def route_book(self,f):
        def get(*args,**kw):
            book=f(*args,**kw)
            if self.current is not None:self.book=book
            return book
        return get
    def trip(self,f):
        def get(op,a,b,ids,*,strict):
            if self.current is None:return f(op,a,b,ids,strict=strict)
            before=op.work['trip_cache_hits']
            v=self.timed(f,'shared.trip')(op,a,b,ids,strict=strict)
            hit=op.work['trip_cache_hits']!=before
            self.current['trip_hits' if hit else 'trip_misses']+=1
            if v:
                source,target=a['path'][0],a['path'][-1]
                self.trip_rows.setdefault((source,target,tuple(ids),v[0],v[1]),set()).add((
                    tuple((x['id'],x['from'],x['to'],x['days']) for x in a['routes']),
                    tuple((x['id'],x['from'],x['to'],x['days']) for x in b['routes']),hit))
            return v
        return get
    def refresh(self,f):
        def run(cache,state,owner,plan):
            if self.current is None:return f(cache,state,owner,plan)
            lanes=set(cache.lanes);old=cache.plan;paid=set(cache.dirty);holds=cache.holds.copy();blocks=cache.blocked_pairs.copy()
            changed={k for k in plan.budgets if old and (plan.budgets[k]!=old.budgets.get(k) or plan.cities[k]!=old.cities.get(k))}
            ans=f(cache,state,owner,plan)
            held={k for a,b,*_ in holds ^ cache.holds for k in (a,b)}
            paired={(a,b) for _,a,b in blocks ^ cache.blocked_pairs}
            for lane in lanes-set(cache.lanes):
                reasons=[tag for k,prefix in zip(lane,('source','target')) for ok,tag in (
                  (k in paid,prefix+'_touched'),(k in changed,prefix+'_forecast_or_budget'),(k in held,prefix+'_hold')) if ok]
                if lane in paired:reasons.append('reverse_or_market_blocker')
                self.invalid[lane]=reasons or ['cache_refresh']
            return ans
        return run
    def miss(self,op,source,target,demand,entry,gates):
        if self.current is None:return
        lane=source,target
        if entry is None:
            why=self.invalid.pop(lane,None) or (['no_prior_lane'] if lane not in self.ever else ['cleared_or_new_route_book'])
        else:
            why=['demand.'+v.name for v in fields(demand) if getattr(demand,v.name)!=getattr(entry[0],v.name)]
            if entry[1]!=gates:why.append('book_threshold')
        self.misses[lane]=why
        self.ever.add(lane)
        self.current['invalidations'].update(why)
    def hit(self,rows):
        if self.current is not None:self.current['reused'].update(r.channel for r in rows)
    def fresh(self,f):
        def gen(op,demands,plan,**kw):
            self.trip_rows={}
            for row in f(op,demands,plan,**kw):
                if self.current is not None:
                    key=row.key
                    s,t=(op.state.cities[k] for k in (row.source,row.target))
                    snapshots=dict(source_stock=(s.grain,s.gold,s.reserves),target_stock=(t.grain,t.gold,t.reserves),
                        source_roster=tuple(s.roster.officer_ids),target_roster=tuple(t.roster.officer_ids),
                        ownership=(s.owner,t.owner),market=(grain_market.available(op.state,s.id,'buy'),grain_market.available(op.state,t.id,'buy')),
                        protected=(plan.budgets[s.id]['reserved_grain'],plan.budgets[s.id]['wage_gold']),
                        books=command_books.remaining(op.state,op.owner),demand=row.demand,
                        payment=(row.gold,row.rations,row.load,row.command_books),delivery=(row.net,row.conservative_net,row.arrival,row.conservative_arrival))
                    facts=self.trip_rows.get((row.source,row.target,row.escorts,row.days,row.return_days),())
                    paths={(a,b) for a,b,hit in facts}
                    if len(paths)==1:snapshots['paths']=next(iter(paths))
                    prior=self.prev_quotes.get(key)
                    delta=None if prior is None else sorted(k for k in snapshots.keys()|prior.keys() if snapshots.get(k)!=prior.get(k))
                    self.prev_quotes[key]=snapshots
                    self.current['fresh'].append(dict(channel=row.channel,source=s.id,target=t.id,mode=row.mode,
                       escorts=row.escorts,why=self.misses.get((s.id,t.id),['uncached_provider']),
                       changed_since_same_bid=delta,observed_fields=sorted(snapshots),trip_cache=sorted({hit for a,b,hit in facts}),
                       eligible_at_quote=True))
                yield row
        return gen
    def finish(self):return dict(generations=self.rows)
