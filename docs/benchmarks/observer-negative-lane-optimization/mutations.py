"""Append to integrated.py for one separate candidate diagnostic, with DETAIL=False."""
from functools import wraps
from collections import defaultdict
from time import perf_counter

BaseProfile=RecoveryProfile


class RecoveryProfile(BaseProfile):
    def __init__(self):
        super().__init__()
        after=CityOfferCache.after_order

        @wraps(after)
        def order(cache,row,success):
            if self.active is not None:
                self.active.setdefault("mutations",[]).append(dict(
                    operation="order",generation=self.gen,source=row.source,target=row.target,
                    channel=row.channel,success=success))
            return after(cache,row,success)
        CityOfferCache.after_order=order

        def wrap(cls,name):
            original=getattr(cls,name)
            @wraps(original)
            def note(obj,*args):
                ix=obj.index if cls is CityOfferCache else obj
                if self.active is None or ix is None:
                    return original(obj,*args)
                before={k:v.valid for k,v in ix.targets.items()}
                result=original(obj,*args)
                changed=[k for k,mask in before.items() if k not in ix.targets or ix.targets[k].valid!=mask]
                self.active.setdefault("mutations",[]).append(dict(
                    operation=name,generation=self.gen,arguments=[sorted(arg) if isinstance(arg,set) else arg for arg in args],
                    changed=changed,fully_removed=[k for k in changed if k not in ix.targets],
                    invalidated_lanes=sum((before[k] & ~(ix.targets[k].valid if k in ix.targets else 0)).bit_count() for k in changed)))
                return result
            setattr(cls,name,note)
        wrap(LaneIndex,"discard_pair")
        wrap(LaneIndex,"discard_cities")
        wrap(CityOfferCache,"clear_lanes")

    def begin(self,op,active,plan,gates):
        super().begin(op,active,plan,gates)
        if self.current is None or op.city_offers.index is None:return
        ix=op.city_offers.index
        rows=[(d.key,t.blockers) for target,d in active.items()
              if (t:=ix.targets.get(target)) is not None and t.demand==d and t.gates==gates and t.valid]
        self.current["valid_target_reads"]=len(rows)
        self.current["signatures"]=sum(len(s) for _,s in rows)
        # One clock for nine whole-page replays. Include final update of a seeded Counter.
        seed={k:dict(f) for k,f in op.failures.items()}
        def replay(with_reasons):
            failures=defaultdict(Counter,{k:Counter(f) for k,f in seed.items()})
            for key,signatures in rows:
                if not with_reasons:continue
                totals={}
                for sig,bits in sorted(signatures.items(),key=lambda pair:pair[1]&-pair[1]):
                    n=bits.bit_count()
                    for reason,count in sig:
                        totals[reason]=totals.get(reason,0)+n*count
                if totals:failures[key].update(totals)
        costs={}
        for flag in ([True,False] if len(self.active["pages"])%2 else [False,True]):
            start=perf_counter()
            for _ in range(9):replay(flag)
            costs[flag]=(perf_counter()-start)*1000/9
        self.current["grouped_ordered_rejection_ms"]=costs[True]-costs[False]
