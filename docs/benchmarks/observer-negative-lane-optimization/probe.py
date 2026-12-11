"""Diagnostic code injected only in a restored control worker. time once per page/group."""
from collections import Counter,defaultdict
from functools import wraps
from inspect import getsource
from textwrap import dedent
from time import perf_counter
from remake import transport_coordination as tc, transport_candidates as bids, faction_economy as fe
from remake.transport_offer_cache import CityOfferCache


# Each grouped loop touches real lane objects. Differences include interpreter
# overhead. Vary the order by page and retain signed estimates.
def stages():
    start = """def scan(cache,active,sources,gates):
    groups=defaultdict(list)
    for target,demand in active.items():
        missing=[]
        for source in sources:
"""
    bodies=[
        'pass',
        'key=source,target',
        'entry=cache.lanes.get((source,target))',
        'entry=cache.lanes.get((source,target))\nif entry is None:continue',
        'entry=cache.lanes.get((source,target))\nif entry is None or entry[0]!=demand:continue',
        'entry=cache.lanes.get((source,target))\nif entry is None or entry[0]!=demand or entry[1]!=gates:continue',
        'entry=cache.lanes.get((source,target))\nif entry is None or entry[0]!=demand or entry[1]!=gates:\n    missing.append(source)\n    continue',
    ]
    names=['walk','tuple','lookup','presence','demand','gates','missing_groups']
    result={}
    for i,body in enumerate(bodies):
        code=start+'\n'.join('            '+line for line in body.splitlines())
        if i==6:code+='\n        if missing:groups[tuple(missing)].append(demand)'
        d={'defaultdict':defaultdict}
        exec(code,d)
        result[names[i]]=d['scan']
    return result


def replay_hits(groups,reason_mode):
    work=Counter();outputs=defaultdict(list);fail=defaultdict(Counter)
    for target,demand,entries in groups:
        for entry in entries:
            rows,reasons=entry[2:]
            work['reused_city_candidates']+=len(rows)
            outputs[target].extend(rows)
            if reasons and reason_mode:fail[demand.key].update(reasons)


def grouped_ms(fn,args,loops):
    start=perf_counter()
    for _ in range(loops):fn(*args)
    return (perf_counter()-start)*1000/loops


def rewrite(obj,name,changes):
    src=dedent(getsource(getattr(obj,name)))
    for a,b in changes:
        assert src.count(a)==1,(name,a)
        src=src.replace(a,b)
    scope=getattr(obj,name).__globals__
    local={}
    exec(compile(src,'<grouped-lane-observer>','exec'),scope,local)
    setattr(obj,name,local[name])


class RecoveryProfile:
    def __init__(self):
        self.reset()
        self.scans=stages()
        self.detail=DETAIL
        for mod in (bids.__dict__,CityOfferCache.refresh.__globals__):mod['_lane_probe']=self
        run=tc._run_recovery
        @wraps(run)
        def phase(g,s,o,p):
            start=perf_counter()
            self.active=dict(owner=o,phase=p,pages=[],refresh_ms=0.,index_invalidation_ms=0.,index_setup_ms=0.,teardown_ms=0.)
            self.gen=0
            self.index=PriceIndex() if not self.detail else None
            try:return run(g,s,o,p)
            finally:
                t=perf_counter()
                self.index=None
                self.active['teardown_ms']=(perf_counter()-t)*1000
                self.active['phase_diagnostic_ms']=(perf_counter()-start)*1000
                self.phases.append(self.active)
                self.active=None;self.page=None
        tc._run_recovery=phase
        plan=fe.plan
        @wraps(plan)
        def planned(*a,**kw):
            result=plan(*a,**kw)
            if self.active is not None and kw.get('economy_memo') is not None:self.gen+=1
            return result
        fe.plan=planned
        rewrite(bids.Pass,'_city_offer_page',[
            ('    groups, by_target =',"    _lane_probe.begin(self,active,plan,gates)\n    groups, by_target ="),
            ('    for target, demand in active.items():',"    _real_start=_lane_probe.clock()\n    for target, demand in active.items():"),
            ('    for sources, batch in groups.items():',"    _lane_probe.scanned(_real_start,self,by_target,groups)\n    for sources, batch in groups.items():"),
            ('        for demand in batch:',"        _insert_start=_lane_probe.clock()\n        for demand in batch:"),
            ('    for target in active:',"        _lane_probe.inserted(_insert_start,cache,sources,batch)\n    for target in active:")])
        rewrite(CityOfferCache,'refresh',[
            ('        self.lanes.pop((source, target), None)',"        self.lanes.pop((source, target), None)\n        _lane_probe.invalidate('pair',source,target)"),
            ('    if self.dirty:',"    if self.dirty:\n        _lane_probe.invalidate('dirty',self.dirty)")])
        fn=CityOfferCache.refresh
        @wraps(fn)
        def refresh(cache,*a):
            t=perf_counter()
            prior=self.active['index_invalidation_ms'] if self.active else 0
            try:return fn(cache,*a)
            finally:
                if self.active:self.active['refresh_ms']+=(perf_counter()-t)*1000-(self.active['index_invalidation_ms']-prior)
        CityOfferCache.refresh=refresh
        # Both route/weather resets and compound clears are real invalidation points.
        old=CityOfferCache.clear
        def clear(cache):
            self.invalidate('clear')
            return old(cache)
        CityOfferCache.clear=clear
        src=dedent(getsource(bids.Pass.build))
        assert src.count('self.city_offers.lanes.clear()')==2
        local={}
        exec(compile(src.replace('self.city_offers.lanes.clear()',"_lane_probe.invalidate('clear'); self.city_offers.lanes.clear()"),'<clear-hooks>','exec'),bids.__dict__,local)
        bids.Pass.build=local['build']
    def reset(self):self.active=None;self.phases=[];self.page=None;self.index=None
    def clock(self):return perf_counter()
    def invalidate(self,kind,*args):
        if self.index is None:return
        start=perf_counter()
        getattr(self.index,kind)(*args)
        self.active['index_invalidation_ms']+=(perf_counter()-start)*1000

    def begin(self,op,active,plan,gates):
        if self.active is None:return
        p=self.page=dict(generation=self.gen,targets=len(active),sources=len(plan.budgets),actual_insert_ms=0.)
        self.active['pages'].append(p)
        cache=op.city_offers
        # Separate detailed run; no low-level timer calls in the counts loop.
        counts=Counter()
        partitions=defaultdict(list)
        for target,demand in active.items():
            bins=defaultdict(list)
            for source in plan.budgets:
                entry=cache.lanes.get((source,target))
                if entry is None or entry[0]!=demand or entry[1]!=gates:
                    counts['missing']+=1
                    continue
                kind=('positive' if entry[2] else 'negative')+('_blocked' if entry[3] else '_plain')
                counts[kind]+=1
                counts[kind+'_reason_keys']+=len(entry[3])
                counts[kind+'_multiplicity']+=sum(entry[3].values()) if entry[3] else 0
                bins[kind].append(entry)
            for kind,entries in bins.items():partitions[kind].append((target,demand,entries))
        p['counts']=counts if self.detail else None
        if self.detail:return
        # Categorization is outside every timed group, and crossing no authority boundary.
        t=perf_counter()
        self.index.bind(plan)
        self.active['index_setup_ms']+=(perf_counter()-t)*1000
        assert not self.index.suspended
        def sparse():
            groups=defaultdict(list);rows={};failures=defaultdict(Counter);n=0
            for target,demand in active.items():
                missing,offers,reasons=self.index.read(target,demand,gates)
                if missing:groups[missing].append(demand)
                rows[target]=list(offers);n+=len(offers)
                if reasons:failures[demand.key].update(reasons)
            return groups,rows,failures,n
        # Read-once and group; first read includes any initial Target allocation/basis reset.
        t=perf_counter()
        self.expected=sparse()
        p['sparse_read_ms']=(perf_counter()-t)*1000
        self.seed={k:list(v.items()) for k,v in op.failures.items()}
        # With short Pyodide clock ticks, batch complementary variants in a fixed rotating order.
        names=list(self.scans);shift=len(self.active['pages'])%len(names);names=names[shift:]+names[:shift]
        p['stages_ms']={k:grouped_ms(self.scans[k],(cache,active,plan.budgets,gates),9) for k in names}
        p['hits_ms']={}
        for k in ('negative_plain','negative_blocked','positive_plain','positive_blocked'):
            sample=partitions[k]
            p['hits_ms'][k]=dict(with_reasons=grouped_ms(replay_hits,(sample,True),9),
                                 without_reasons=grouped_ms(replay_hits,(sample,False),9))
        def valid_negative_scan():
            work=Counter();outputs=defaultdict(list);fail=defaultdict(Counter)
            for target,demand,keys in negative_keys:
                for source in keys:
                    entry=cache.lanes.get((source,target))
                    if entry is None or entry[0]!=demand or entry[1]!=gates:raise AssertionError
                    rows,reasons=entry[2:]
                    work['reused_city_candidates']+=len(rows);outputs[target].extend(rows)
                    if reasons:fail[demand.key].update(reasons)
        negative_keys=[(target,d,[s for s in plan.budgets if (x:=cache.lanes.get((s,target))) is not None and x[0]==d and x[1]==gates and not x[2]]) for target,d in active.items()]
        p['negative_only_ms']=grouped_ms(valid_negative_scan,(),9)
    def scanned(self,start,op,by_target,groups):
        if self.active is None:return
        self.page['actual_scan_ms']=(perf_counter()-start)*1000
        if self.detail:return
        expected,rows,reasons,_=self.expected
        assert list(groups.items())==list(expected.items())
        assert all(list(map(id,by_target.get(target,())))==list(map(id,vals)) for target,vals in rows.items())
        actual={k:list(v.items()) for k,v in op.failures.items()}
        predicted={k:Counter(dict(v)) for k,v in self.seed.items()}
        for k,c in reasons.items():predicted.setdefault(k,Counter()).update(c)
        assert list(actual.items())==[(k,list(v.items())) for k,v in predicted.items()]
    def inserted(self,start,cache,sources,batch):
        if self.active is None:return
        self.page['actual_insert_ms']+=(perf_counter()-start)*1000
        if self.detail:return
        t=perf_counter()
        for demand in batch:
            for source in sources:
                _,_,rows,reasons=cache.lanes[source,demand.target]
                self.index.store(demand.target,source,rows,reasons)
        self.page['index_store_ms']=self.page.get('index_store_ms',0.)+(perf_counter()-t)*1000
    def finish(self):return dict(phases=self.phases)
