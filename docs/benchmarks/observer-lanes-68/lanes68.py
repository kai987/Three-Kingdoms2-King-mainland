"""Replay each cached demand against its flat source-ordered ledger, outside timing."""
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'observer-enumeration'))
from enumeration import observe
from remake import transport_candidates as tc
from remake.campaign import Campaign
from remake.transport_offer_cache import CityOfferCache


def run(path):
    pages=[]
    counts=Counter()
    rows=[]
    command=Campaign.command
    refresh=CityOfferCache.refresh
    price=tc.Pass._city_offer_page
    indexed=getattr(CityOfferCache,'read_destination',None)

    class Ledger(dict):
        def get(self,key,default=None):
            # Only individual lookups made by the game use this method.
            counts['individual_reads']+=1
            return super().get(key,default)

    def reset(book,*args,**kw):
        result=refresh(book,*args,**kw)
        if not isinstance(book.lanes,Ledger):
            book.lanes=Ledger(book.lanes)
        return result

    def start(game,name,*args,**kw):
        if name=='observe_turn':
            counts.clear()
            pages.clear()
        result=command(game,name,*args,**kw)
        if name=='observe_turn':
            rows.append(dict(counts=dict(counts),signature=sha256(repr(pages).encode()).hexdigest()))
        return result

    def expected(book,demand,gates):
        absent,offers,reasons=[],[],Counter(seed=1)
        negatives=0
        for s in book.plan.budgets:
            entry=dict.get(book.lanes,(s,demand.target))
            if entry is None or entry[1]!=gates or entry[0]!=demand:
                absent.append(s)
                continue
            if not entry[2]:
                negatives+=1
            offers.extend(entry[2])
            if entry[3]:
                reasons.update(entry[3].ordered)
        return tuple(absent),offers,reasons,negatives

    def check(book,demand,gates,destination,missing_sets):
        absent,offers,reasons,negatives=expected(book,demand,gates)
        if book.destinations is None:
            return indexed(book,demand,gates,destination,missing_sets)
        current=book.destinations.get(demand.target)
        before=len(destination)
        missing,totals=indexed(book,demand,gates,destination,missing_sets)
        actual=Counter(seed=1)
        if totals:
            actual.update(totals)
        assert tuple(missing)==absent
        assert [id(r) for r in destination[before:]]==[id(r) for r in offers]
        assert list(actual.items())==list(reasons.items())
        counts['indexed_targets']+=1
        counts['empty_visits_avoided']+=negatives
        counts['offers_replayed']+=len(offers)
        counts['reasons_replayed']+=sum(reasons.values())-1
        if current is book.destinations[demand.target]:
            counts['signatures']+=len(current.blocked)
        else:
            counts['rebased']+=1
        return missing,totals

    def page(op,demands,plan):
        # Include actual offer order and the full ordered blocker ledger
        # before the caller can attempt an order.
        emitted=[]
        for offer in price(op,demands,plan):
            emitted.append(offer)
            yield offer
        failures=[(key,list(value.items())) for key,value in op.failures.items()]
        pages.append(sha256(repr((emitted,failures)).encode()).hexdigest())
        counts['pages']+=1
        counts['emitted']+=len(emitted)

    with ExitStack() as stack:
        stack.enter_context(patch.object(Campaign,'command',start))
        stack.enter_context(patch.object(CityOfferCache,'refresh',reset))
        stack.enter_context(patch.object(tc.Pass,'_city_offer_page',page))
        if indexed:
            stack.enter_context(patch.object(CityOfferCache,'read_destination',check))
        observed=observe(path)
    return [dict(turn=r['turn'],save=r['save'],rng=r['rng'],**record)
            for r,record in zip(observed,rows,strict=True)]


if __name__=='__main__':
    assert __debug__
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
