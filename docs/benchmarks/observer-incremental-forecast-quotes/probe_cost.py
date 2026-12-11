"""Per-generation exclusive timers for the supported slice, separate from correctness checks."""
from collections import Counter
from functools import wraps
from inspect import getsource
from time import perf_counter
from remake import faction_economy as fe, transport_coordination as tc, transport_demands as td


class RecoveryProfile:
    def __init__(self):
        self.reset()
        self.patch(tc,'_run_recovery',self.phase)
        self.patch(fe,'plan',self.generation)
        for obj,key,label in ((fe,'_forecast_batch','numeric_batch'),(fe,'_monthly_schedule','schedule'),
                              (td,'city_shortage','city_shortage')):
            self.patch(obj,key,lambda f,label=label:self.elapsed(f,label))
        if hasattr(fe,'_rebase_forecast'):
            self.patch(fe,'_rebase_forecast',lambda f:self.elapsed(f,'rebase'))
            source=getsource(td.city_shortages)
            key='            demand = prior[1]'
            assert source.count(key)==1
            td.__dict__['_incremental_count']=self.count
            exec(compile(source.replace(key,"            _incremental_count('shortage_hit')\n"+key),'<hits>','exec'),td.__dict__)
            original=td.city_shortages
            @wraps(original)
            def all_rows(*a,**kw):
                if self.current is None:yield from original(*a,**kw);return
                t=perf_counter();before=self.current['ms']['city_shortage']
                result=list(original(*a,**kw))
                self.current['ms']['shortage_cache_and_assembly']+=(perf_counter()-t)*1000-(self.current['ms']['city_shortage']-before)
                yield from result
            td.city_shortages=all_rows
    def patch(self,obj,name,wrap):
        fn=getattr(obj,name);setattr(obj,name,wraps(fn)(wrap(fn)))
    def reset(self):
        self.rows=[];self.stack=[];self.stage=None;self.current=None
    def count(self,key):
        if self.current is not None:self.current['counts'][key]+=1
    def phase(self,f):
        def run(g,s,o,p):
            self.stage=p;self.gen=0
            try:return f(g,s,o,p)
            finally:self.stage=None;self.current=None
        return run
    def generation(self,f):
        def run(game,state,owner,*args,**kw):
            if self.stage is None or kw.get('economy_memo') is None:return f(game,state,owner,*args,**kw)
            self.gen+=1
            self.current=dict(owner=owner,phase=self.stage,generation=self.gen,ms=Counter(),counts=Counter())
            self.rows.append(self.current)
            return self.elapsed(f,'plan_other')(game,state,owner,*args,**kw)
        return run
    def elapsed(self,f,label):
        def run(*a,**kw):
            if self.current is None:return f(*a,**kw)
            self.stack.append(0.)
            start=perf_counter()
            try:
                result=f(*a,**kw)
                if label=='rebase' and result is not None:self.count('rebase_hit')
                return result
            finally:
                spent=(perf_counter()-start)*1000
                self.current['ms'][label]+=spent-self.stack.pop()
                self.count(label)
                if self.stack:self.stack[-1]+=spent
        return run
    def finish(self):return dict(generations=self.rows)
