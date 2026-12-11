"""Price a phase-local sparse table on live provider inputs without proposing an order."""
from collections import Counter


class Target:
    def __init__(self,demand,gates):
        self.demand=demand
        self.gates=gates
        self.valid=0
        self.templates={}
        self.positive={}

    def drop(self,mask):
        if not self.valid & mask:
            return
        self.valid &= ~mask
        self.templates={key:bits & ~mask for key,bits in self.templates.items() if bits & ~mask}
        self.positive={bit:rows for bit,rows in self.positive.items() if not bit & mask}

    def store(self,bit,offers,reasons):
        self.valid |= bit
        if offers:
            self.positive[bit]=offers
        if reasons:
            key=tuple(reasons.items())
            self.templates[key]=self.templates.get(key,0) | bit

    def replay(self):
        # The lowest source bit dates the first occurrence of each complete
        # ordered reason signature. Mixed positive and negative lanes share it.
        totals={}
        for key,bits in sorted(self.templates.items(),key=lambda pair: pair[1]&-pair[1]):
            n=bits.bit_count()
            for reason,count in key:
                totals[reason]=totals.get(reason,0)+n*count
        rows=[row for bit in sorted(self.positive) for row in self.positive[bit]]
        return rows,totals


class PriceIndex:
    def __init__(self):
        self.sources=None
        self.bits={}
        self.all_bits=0
        self.targets={}
        self.suspended=False
        self.plan=None

    def clear(self):
        self.targets.clear()

    def bind(self,plan):
        if self.plan is plan:return
        self.plan=plan
        sources=tuple(plan.budgets)
        if self.sources is None:
            self.sources=sources
            self.bits={key:1<<i for i,key in enumerate(sources)}
            self.all_bits=(1<<len(sources))-1
        elif self.sources!=sources:
            # The underlying lane dictionary remains the authority on this rare path.
            self.clear()
            self.suspended=True

    def pair(self,a,b):
        r=self.targets.get(b)
        if r is not None:r.drop(self.bits.get(a,0))

    def dirty(self,cities):
        mask=0
        for k in cities:
            self.targets.pop(k,None)
            mask |= self.bits.get(k,0)
        if mask:
            for r in self.targets.values():r.drop(mask)

    def read(self,target,demand,gates):
        r=self.targets.get(target)
        if r is None or r.demand!=demand or r.gates!=gates:
            self.targets[target]=Target(demand,gates)
            return self.sources,(),{}
        missing=self.all_bits & ~r.valid
        if missing==self.all_bits:
            return self.sources,(),{}
        sources=[]
        while missing:
            bit=missing & -missing
            sources.append(self.sources[bit.bit_length()-1])
            missing ^= bit
        rows,reasons=r.replay()
        return tuple(sources),rows,reasons

    def store(self,target,source,offers,reasons):
        self.targets[target].store(self.bits[source],offers,reasons)
