"""Shallow phase-cache footprint and live alias counts outside acceptance timing."""
from functools import wraps
from sys import getsizeof
from remake import transport_coordination as tc
class RecoveryProfile:
    def __init__(self):
        self.reset()
        fn=tc._discover
        @wraps(fn)
        def observe(g,s,o,plan,*args):
            inputs=getattr(plan,'_shortage_inputs',None)
            if inputs is None:return fn(g,s,o,plan,*args)
            rows,memo=inputs
            old_tokens=sum(token is not rows.get(k) for k,(token,_) in memo.items())
            value=fn(g,s,o,plan,*args)
            demands={id(d):d for _,d in memo.values() if d is not None}
            self.samples.append(dict(owner=o,entries=len(memo),pinned_old_tokens_at_refresh=old_tokens,
                retained_demand_objects=len(demands),table_and_pair_bytes=getsizeof(memo)+sum(map(getsizeof,memo.values())),
                shallow_demand_bytes=sum(getsizeof(d)+getsizeof(d.installments) for d in demands.values())))
            return value
        tc._discover=observe
    def reset(self):self.samples=[]
    def finish(self):return dict(memory=self.samples)
