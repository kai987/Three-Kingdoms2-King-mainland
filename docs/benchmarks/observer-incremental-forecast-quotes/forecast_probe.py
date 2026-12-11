"""Read-only per-generation accounting. Source markers are checked against the pinned engine."""
from collections import Counter
from functools import wraps
from inspect import getsource
from time import perf_counter
from sys import getsizeof
from remake import faction_economy as fe, transport_coordination as tc, military_budget as mb


def fields_changed(before, after):
    return [k for k in before.keys() | after.keys() if before.get(k)!=after.get(k)]


class RecoveryProfile:
    def __init__(self):
        self.reset()
        self.patch(tc,'_run_recovery',self.phase)
        # The injected counter observes the actual memo branch, never decides a hit.
        def edit(name, edits):
            source=getsource(getattr(fe,name))
            for old,new in edits:
                assert source.count(old)==1,old
                source=source.replace(old,new)
            fe.__dict__['_forecast_witness']=self
            exec(compile(source,'<forecast-counter>','exec'),fe.__dict__)
        edit('plan',[
            ('    for key, row in budgets.items():\n        city =', '    _validation_start = _forecast_witness.clock()\n    for key, row in budgets.items():\n        city ='),
            ('                budgets[key], forecast[key] =', "                _forecast_witness.hit(key,'complete_row')\n                budgets[key], forecast[key] ="),
            ('                reused[key] =', "                _forecast_witness.hit(key,'forecast_memo')\n                reused[key] ="),
            ('    fresh = _forecast_batch', "    _forecast_witness.timer('signature_checks_and_hit_assembly',_validation_start)\n    fresh = _forecast_batch"),
            ('    for key, row in (updated','    _assembly_start = _forecast_witness.clock()\n    for key, row in (updated'),
            ('    return FactionEconomyPlan(owner, budgets, forecast,', "    _forecast_witness.timer('miss_assembly_and_capacity',_assembly_start)\n    return FactionEconomyPlan(owner, budgets, forecast,")])
        edit('_forecast_batch',[
            ('            prior = cached[1]', "            _forecast_witness.hit(key,'numeric_memo')\n            prior = cached[1]"),
            ('            signatures[key] = signature', "            _forecast_witness.hit(key,'fresh_kernel')\n            signatures[key] = signature")])
        self.patch(fe,'plan',self.plan)
        self.patch(fe,'_monthly_schedule',self.schedule)
        self.patch(mb,'budgets',lambda f:self.elapsed(f,'military_budgets'))
        self.patch(fe,'_forecast_batch',lambda f:self.elapsed(f,'numeric_batch_inclusive'))

    def reset(self):
        self.rows=[]
        self.current=None
        self.owner=None
        self.previous={}
        self.stack=[]

    def patch(self,obj,name,wrapper):
        f=getattr(obj,name)
        setattr(obj,name,wraps(f)(wrapper(f)))

    def phase(self,f):
        def run(g,s,o,p):
            self.owner=(o,p)
            self.previous={}
            self.gen=0
            try:return f(g,s,o,p)
            finally:self.owner=None;self.previous={}
        return run

    def clock(self):
        return perf_counter() if self.current is not None else 0

    def timer(self,key,start):
        if self.current is not None:self.current['ms'][key]+=(perf_counter()-start)*1000

    def hit(self,k,kind):
        if self.current is not None:self.current['paths'][k]=kind

    def elapsed(self,fn,label):
        def run(*a,**kw):
            t=self.clock()
            try:return fn(*a,**kw)
            finally:self.timer(label,t)
        return run

    def schedule(self,f):
        def run(g,s,c,row,turns,inc,cache):
            if self.current is None:return f(g,s,c,row,turns,inc,cache)
            prev=cache.get(c.id) if cache is not None else None
            t=perf_counter()
            result=f(g,s,c,row,turns,inc,cache)
            hit=prev is not None and prev[1] is result
            self.timer('schedule_hit' if hit else 'schedule_miss',t)
            self.current['schedules'][c.id]='hit' if hit else 'miss'
            return result
        return run

    def plan(self,f):
        def run(g,s,o,*args,**kw):
            if self.owner is None or kw.get('economy_memo') is None:return f(g,s,o,*args,**kw)
            self.gen+=1
            row=dict(owner=o,phase=self.owner[1],generation=self.gen,paths={},schedules={},ms=Counter(),changes={})
            self.current=row
            start=perf_counter()
            plan=f(g,s,o,*args,**kw)
            row['ms']['plan_inclusive']=(perf_counter()-start)*1000
            self.current=None
            row['requested']=len(plan.cities)
            row['previous']=len(self.previous)
            memo=kw['economy_memo']
            books=tc.command_books.remaining(s,o)
            row['books']=books
            for k,forecast in plan.cities.items():
                c=s.cities[k];b=plan.budgets[k]
                dev=s.extension['city_development']['cities'][k]
                direct=dict(grain=c.grain,gold=c.gold,reserves=c.reserves,
                            roster=tuple(c.roster.officer_ids),active=b['active'],residents=b['residents'],
                            garrison=b['garrison'],wage_grain=b['wage_grain'],wage_gold=b['wage_gold'],
                            development=tuple(sorted(dev.items())))
                # Copy comparisons outside the plan clock; identity alone would miss nested data changes.
                flows=memo[k][1]
                indirect=dict(zip(('horizon','held_grain','staging_present','staging','winter',
                     'shipments','due','uncertain','conditional','convoy_receipts','wharf'),flows,strict=True))
                indirect.update(front=b['front'],threat=b['threatened'])
                prev=self.previous.get(k)
                if prev:
                    changed=sorted(fields_changed(prev[0],direct))
                    secondary=sorted(fields_changed(prev[1],indirect))
                    if changed or secondary:row['changes'][k]=[changed,secondary]
                self.previous[k]=direct,indirect
            row['forecast_containers_bytes']=sum(getsizeof(x)+sum(getsizeof(getattr(x,k)) for k in
                ('gaps','balances','timeline','receipts','risky_receipts','conditional_receipts','convoy_receipts','wharf_receipts'))
                for x in plan.cities.values())
            assert len(row['paths'])==len(plan.cities)
            self.rows.append(row)
            return plan
        return run

    def finish(self):
        return dict(generations=self.rows)
