"""Deterministic edge grid on the prototype; independent daily debit and cap calculation."""
import json,random,sys
from pathlib import Path
from remake import faction_economy as fe,logistics
rng=random.Random(2101)
def scalar(grain,held,fixed,safety,timeline,receipts,docks,late):
    stock=max(0,grain-held);steps=[];settled=[];prefix=0;reserve=0;zero=0 if not grain and fixed else None
    for i,(harvest,due,_) in enumerate(timeline,1):
        prefix+=due-harvest;reserve=max(reserve,prefix)
        available=min(logistics.LIMIT,min(logistics.LIMIT,stock+docks.get(i,0))+harvest)
        deficit=max(0,due-available);stock=max(0,available-due)
        if deficit and zero is None:zero=i
        steps.append((i,deficit));settled.append(stock)
        stock=min(logistics.LIMIT,stock+receipts.get(i,0))
    return fe.Forecast(fixed,zero,steps,reserve,max(0,safety-stock-late),settled,
        {i:receipts.get(i,0) for i in range(1,10)},tuple((h,d,receipts.get(i,0)) for i,(h,d,_) in enumerate(timeline,1)),
        logistics.LIMIT-max(0,grain-held),steps[0][1],wharf_receipts=dict(docks))
n=0
for grain in (0,1,1000,logistics.LIMIT-1,logistics.LIMIT):
    for _ in range(160):
        held=rng.choice((0,500,logistics.LIMIT));safety=rng.randrange(2500);fixed=rng.randrange(1800)
        receipts={i:rng.randrange(1000) for i in range(1,14) if rng.randrange(3)==0}
        docks={i:rng.randrange(1000) for i in range(1,10) if rng.randrange(4)==0}
        timeline=tuple((rng.randrange(1800),rng.randrange(1400),0) for i in range(9))
        months=[(100,50,0)]*3
        old=(9,500,0,fixed,safety,888,0,months,(),())
        prior=scalar(500,0,fixed,safety,timeline,{}, {},0)
        sig=(9,grain,held,fixed,safety,888,0,months,tuple(receipts.items()),tuple(docks.items()))
        actual=fe._rebase_forecast((old,prior),sig,receipts,docks)
        expected=scalar(grain,held,fixed,safety,timeline,receipts,docks,sum(v for t,v in receipts.items() if t>9))
        assert actual==expected
        assert fe._rebase_forecast((old,prior),(*sig[:7],[(100,50,10)]*3,*sig[8:]),receipts,docks) is None
        n+=1
Path(sys.argv[1]).write_text(json.dumps(dict(grid=n,seed=2101,changed_climate_fallback=n))+'\n')
