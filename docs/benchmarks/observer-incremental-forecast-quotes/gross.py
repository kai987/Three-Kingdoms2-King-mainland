"""Mark calls B would skip in A; A always executes and checks the complete scalar demand."""
from collections import Counter
from functools import wraps
from time import perf_counter
from remake import transport_coordination as tc, faction_economy as fe, transport_demands as td, strategic_granary

class RecoveryProfile:
    def __init__(self):
        self.reset()
        outer=tc._run_recovery
        @wraps(outer)
        def phase(g,s,o,p):
            self.phase=p;self.gen=0;self.memo={}
            try:return outer(g,s,o,p)
            finally:self.phase=None;self.row=None;self.memo.clear()
        tc._run_recovery=phase
        plan=fe.plan
        @wraps(plan)
        def planned(g,s,o,**kw):
            result=plan(g,s,o,**kw)
            if self.phase is not None and kw.get('economy_memo') is not None:
                self.gen+=1;self.tokens=kw['economy_memo']
                self.reserved={r['target'] for r in strategic_granary.commitments(s) if r['owner']==o}
                self.row=dict(owner=o,phase=self.phase,generation=self.gen,counts=Counter(),ms=Counter())
                self.rows.append(self.row)
            return result
        fe.plan=planned
        fn=td.city_shortage
        @wraps(fn)
        def timed(g,s,plan,key):
            if self.row is None:return fn(g,s,plan,key)
            prior=self.memo.get(key)
            hit=key not in self.reserved and prior is not None and prior[0] is self.tokens[key]
            t=perf_counter();answer=fn(g,s,plan,key);ms=(perf_counter()-t)*1000
            tag='would_reuse' if hit else 'mandatory'
            self.row['counts'][tag]+=1;self.row['ms'][tag]+=ms
            if hit:assert answer==prior[1]
            if key in self.reserved:self.memo.pop(key,None)
            else:self.memo[key]=self.tokens[key],answer
            return answer
        td.city_shortage=timed
    def reset(self):self.rows=[];self.row=None;self.phase=None
    def finish(self):return dict(generations=self.rows)
