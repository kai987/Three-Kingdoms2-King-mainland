"""Identical boundaries in independent stock/candidate workers. No shadow commands."""
from collections import Counter
from functools import wraps
from hashlib import sha256
from inspect import getsource
from textwrap import dedent
import json
import sys
import weakref
from time import perf_counter
from remake import transport_candidates as bids,transport_coordination as tc,faction_economy as fe
from remake.transport_offer_cache import CityOfferCache
try:
    from remake.transport_lane_index import LaneIndex
except ImportError:
    LaneIndex=None


def digest(value):
    return sha256(json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def instrument(obj,name,pairs):
    fn=getattr(obj,name)
    s=dedent(getsource(fn))
    for a,b in pairs:
        assert s.count(a)==1,(name,a)
        s=s.replace(a,b)
    scope=fn.__globals__;local={}
    exec(compile(s,'<integrated-lane-diagnostic>','exec'),scope,local)
    setattr(obj,name,local[name])


class RecoveryProfile:
    def __init__(self):
        self.reset()
        self.weak=[]
        for scope in (bids.__dict__,CityOfferCache.refresh.__globals__):scope['_negative_trace']=self
        original=tc._run_recovery
        @wraps(original)
        def phase(g,s,o,p):
            self.active=dict(owner=o,phase=p,pages=[],refresh=0.,init_invalidate=0.,counts=Counter())
            self.gen=0
            start=perf_counter()
            try:return original(g,s,o,p)
            finally:
                self.active['inclusive_ms']=(perf_counter()-start)*1000
                self.phases.append(self.active)
                self.active=None;self.current=None
        tc._run_recovery=phase
        plan=fe.plan
        @wraps(plan)
        def planned(*a,**kw):
            result=plan(*a,**kw)
            if self.active is not None and kw.get('economy_memo') is not None:self.gen+=1
            return result
        fe.plan=planned
        instrument(bids.Pass,'_city_offer_page',[
            ('    groups, by_target =', "    _negative_trace.begin(self,active,plan,gates)\n    _scan_start=perf_counter_lane()\n    groups, by_target ="),
            ('    for sources, batch in groups.items():',"    _negative_trace.scanned(_scan_start,self,active,by_target,groups)\n    for sources, batch in groups.items():"),
            ('        for demand in batch:',"        _write_start=perf_counter_lane()\n        for demand in batch:"),
            ('    for target in active:',"        _negative_trace.wrote(_write_start)\n    _negative_trace.finish_page(self,active,by_target)\n    for target in active:")])
        bids.__dict__['perf_counter_lane']=perf_counter
        refresh=CityOfferCache.refresh
        @wraps(refresh)
        def updated(cache,*a):
            start=perf_counter()
            if self.active is None:return refresh(cache,*a)
            old=self.active['init_invalidate']
            result=refresh(cache,*a)
            self.active['refresh']+=(perf_counter()-start)*1000-(self.active['init_invalidate']-old)
            return result
        CityOfferCache.refresh=updated
        if LaneIndex:
            self.patch_index('__init__')
            self.patch_index('discard_cities')
            self.patch_index('discard_pair')

    def patch_index(self,name):
        fn=getattr(LaneIndex,name)
        @wraps(fn)
        def call(index,*args):
            stats=self.active
            if stats is None:return fn(index,*args)
            if DETAIL and name!='__init__':
                targets=index.targets
                if name=='discard_pair':
                    a,b=args;t=targets.get(b);mask=index.bits.get(a,0)
                    stats['counts']['pair_summaries_touched']+=int(t is not None and bool(t.valid & mask))
                else:
                    dirty=args[0];mask=sum(index.bits.get(k,0) for k in dirty)
                    stats['counts']['whole_target_discards']+=sum(k in targets for k in dirty)
                    stats['counts']['partial_target_discards']+=sum(t not in dirty and bool(table.valid & mask) for t,table in targets.items())
            start=perf_counter()
            result=fn(index,*args)
            stats['init_invalidate']+=(perf_counter()-start)*1000
            if DETAIL and name=='__init__':self.weak.append(weakref.ref(index))
            return result
        setattr(LaneIndex,name,call)

    def reset(self):self.active=None;self.current=None;self.phases=[];self.weak=[]
    def begin(self,op,active,plan,gates):
        if self.active is None:return
        p=self.current=dict(gen=self.gen,scan=0.,insert=0.)
        self.active['pages'].append(p)
        if DETAIL:
            p['seed']=digest([(k,list(v.items())) for k,v in op.failures.items()])
            p['active']=digest([(k,d.key) for k,d in active.items()])
            if LaneIndex and op.city_offers.index is not None:
                index=op.city_offers.index
                counts=self.active['counts']
                for target,d in active.items():
                    table=index.targets.get(target)
                    if table is not None and table.demand==d and table.gates==gates:
                        counts['empty_source_visits_avoided']+=table.valid.bit_count()-len(table.positive)
                        counts['positive_sources_replayed']+=len(table.positive)
                        counts['ordered_signatures_read']+=len(table.blockers)
                    else:counts['new_or_rebased_target']+=1

    def scanned(self,t,op,active,by_target,groups):
        if self.current is None:return
        self.current['scan']=(perf_counter()-t)*1000
        if DETAIL:
            self.current.update(missing_groups=list((sources,[d.key for d in ds]) for sources,ds in groups.items()),
                cached_offers=digest([(k,[r.key for r in by_target.get(k,())]) for k in active]),
                cached_failures=[(k,list(v.items())) for k,v in op.failures.items()])
    def wrote(self,t):
        if self.current is not None:self.current['insert']+=(perf_counter()-t)*1000
    def finish_page(self,op,active,by_target):
        if self.current is None or not DETAIL:return
        self.current.update(all_city_offers=digest([(k,[r.key for r in by_target.get(k,())]) for k in active]),
                            all_city_failures=[(k,list(v.items())) for k,v in op.failures.items()])
        index=getattr(op.city_offers,'index',None)
        if index is not None:
            # Count index-owned objects once. Catalog identifiers and referenced offers belong to the flat cache.
            seen=set()
            def size(obj):
                i=id(obj)
                if i in seen:return 0
                seen.add(i);return sys.getsizeof(obj)
            n=size(index)+size(index.__dict__)+size(index.sources)+size(index.bits)+sum(size(v) for v in index.bits.values())+size(index.all_sources)+size(index.targets)
            for table in index.targets.values():
                n+=size(table)+size(table.valid)+size(table.positive)+size(table.blockers)
                for key,bits in table.blockers.items():n+=size(key)+sum(size(pair) for pair in key)+size(bits)
            self.current['estimated_index_bytes']=n
    def finish(self):
        return dict(phases=self.phases,indexes_created=len(self.weak),retained=sum(r() is not None for r in self.weak))
