"""Read-only check of each real provider group against a new planner in the same state."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'observer-enumeration'))
from enumeration import observe
from remake import transport_candidates as tc, supply_batch
from remake.campaign import Campaign
from remake.transport_offer_cache import CityOfferCache


def replay(path):
    history=[]
    orders=Counter()
    scope=[]
    command=Campaign.command
    generate=tc.Pass._city_routes
    apply=CityOfferCache.after_order

    def record(game, name, *args, **kw):
        if name=='observe_turn':
            scope.clear()
            orders.clear()
        result=command(game,name,*args,**kw)
        if name=='observe_turn':
            history.append(dict(groups=len(scope),offers=sum(x[1] for x in scope),
                                pairs=sum(x[2] for x in scope),actions=dict(orders),
                                rejected=sum(x[3] for x in scope),
                                signature=sha256(repr(scope).encode()).hexdigest()))
        return result

    def invalidate(book,row,success):
        orders[row.channel if success else 'failed']+=1
        apply(book,row,success)

    def reasons(op):
        return sorted((pair,tuple(counts.items())) for pair,counts in op.lane_reasons.items() if counts)

    def verify(op,needs,plan,*,sources=None):
        offered=[]
        for item in generate(op,needs,plan,sources=sources):
            offered.append(item)
            yield item
        if sources is None:
            assert op.lane_reasons is None
            return
        # Use the current holdings, decisions and reservations, with no prior
        # channel rows, price, crew, failure history or visited route pairs.
        new=tc.Pass(op.game,op.state,op.owner,efficient=op.efficient,features=op.features)
        new.followup_targets=op.followup_targets
        new.city_offers=CityOfferCache()
        new.city_offers.refresh(op.state,op.owner,plan)
        new.lane_reasons=defaultdict(tc._LaneReasons)
        if op.route_facts is not None:
            new.route_facts=supply_batch.RouteFacts()
        fresh=list(generate(new,needs,plan,sources=sources))
        assert offered==fresh and repr(offered)==repr(fresh),(op.state.turn,op.owner,len(scope))
        blocked=reasons(op)
        assert blocked==reasons(new),(op.state.turn,op.owner,len(scope),'blocks')
        digest=sha256(repr((tuple(sorted(sources)),needs,offered,blocked)).encode()).hexdigest()
        scope.append((digest,len(offered),len(needs)*len(sources),
                      sum(n for _,counts in blocked for _,n in counts)))

    with (patch.object(Campaign,'command',record),patch.object(CityOfferCache,'after_order',invalidate),
          patch.object(tc.Pass,'_city_routes',verify)):
        runs=observe(path)
    return [dict(turn=obs['turn'],save=obs['save'],rng=obs['rng'],**row)
            for obs,row in zip(runs,history,strict=True)]


if __name__=='__main__':
    assert __debug__
    print(json.dumps(replay(Path(sys.argv[1])),indent=2))
