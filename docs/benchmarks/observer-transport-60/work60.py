"""Untimed channel diagnostics on the actual scheduler. No pricing or policy replacements."""
from collections import Counter,defaultdict
from functools import wraps
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'observer-enumeration'))
from enumeration import observe
from remake import (army_relief,grain_dispatch,regional_market,logistics,regional_procurement,
                    transport_candidates,granary_planning,transport_capacity,winter_forecast,
                    winter_transport,march_supply,supply_batch)
from remake.campaign import Campaign


def collect(path):
    by_turn={}
    phase=None
    counts=Counter()
    distinct=defaultdict(set)
    held={}
    def count(key,identity=None):
        if phase is not None:
            counts[key]+=1
            if identity is not None:
                distinct[key].add(identity)

    def keep(obj):
        held[id(obj)]=obj
        return id(obj)

    command=Campaign.command
    @wraps(command)
    def run(game,cmd,*args,**kwargs):
        if cmd=='observe_turn':
            turn=game.state.turn
            counts.clear()
            distinct.clear()
            held.clear()
        result=command(game,cmd,*args,**kwargs)
        if cmd=='observe_turn':
            by_turn[turn]=dict(calls=dict(counts),distinct={k:len(v) for k,v in distinct.items()})
        return result

    generate=transport_candidates.Pass._city_routes
    @wraps(generate)
    def scope(op,demands,plan,*,sources=None):
        nonlocal phase
        phase='small' if sources is not None and len(sources)<=2 else 'wide'
        try:
            count(phase+'_calls')
            for v in generate(op,demands,plan,sources=sources):
                count('offers_'+v.channel)
                yield v
            for key,reasons in (op.lane_reasons or {}).items():
                count('reason_maps',tuple(reasons.items()))
        finally:
            phase=None

    def install(stack,owner,attr,metric,key=lambda *a,**kw:None):
        original=getattr(owner,attr)
        @wraps(original)
        def wrapped(*args,**kwargs):
            if metric in ('receipt_scan','conflicts'):
                counts['turn_'+metric]+=1
            if phase is not None:
                count(metric,key(*args,**kwargs))
                if metric in ('projection','meal','safe_options','receipt_scan','trip','physical'):
                    count(phase+'_'+metric)
            return original(*args,**kwargs)
        stack.enter_context(patch.object(owner,attr,wrapped))

    with ExitStack() as stack:
        stack.enter_context(patch.object(Campaign,'command',run))
        stack.enter_context(patch.object(transport_candidates.Pass,'_city_routes',scope))
        install(stack,logistics,'_safe_options','safe_options',
                lambda g,s,a,b,p,*,quotes=None:(keep(quotes),a.id,b.id,p['allow_sea'],p['allow_special']))
        install(stack,grain_dispatch,'_reverse_shipments','receipt_scan')
        install(stack,regional_market,'conflicts','conflicts')
        install(stack,regional_procurement,'_meal','meal',
                lambda g,s,r,i,*,offset=0,batch=None:(keep(r),i,offset,s.officers[i].troops))
        install(stack,army_relief,'ration_budget','ration_budget')
        install(stack,march_supply,'ration_units','unit_reads')
        install(stack,winter_transport,'seasonal_meals','seasonal_meals')
        install(stack,transport_candidates.Pass,'trip','trip',
                lambda op,r,b,ids,*,strict,batch=None:(keep(r),keep(b),tuple(ids),strict))
        install(stack,transport_capacity,'physical','physical',lambda g,s,r,*a,**kw:keep(r))
        install(stack,winter_forecast,'_project','projection')
        from remake import logistics_rules
        install(stack,logistics_rules,'_daily_cargo_weights','loss_profiles')
        install(stack,winter_forecast.ClearPrices,'_price','certificate_prices',lambda obj,r:keep(r))
        install(stack,supply_batch.RouteBatch,'__init__','batches')
        install(stack,regional_procurement.Planner,'_source_offer','market_sources')
        install(stack,granary_planning.Network,'_donor','granary_sources')
        log=observe(path)
    return [dict(turn=r['turn'],save=r['save'],rng=r['rng'],**by_turn[r['turn']]) for r in log]


if __name__=='__main__':
    assert __debug__
    print(json.dumps(collect(Path(sys.argv[1])),indent=2))
