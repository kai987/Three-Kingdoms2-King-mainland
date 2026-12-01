"""Read-only projection of the bound transfer gates on a detached, single-use snapshot."""
from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch
from common import HeadlessCampaign
from remake import army_ration_budget, command_books, domestic, grain_units, logistics, march_supply, regional_market, staging_supply
from remake.campaign import SeedRng, digest
from v3074_protocol import bindings, require


def transfer(game,state,source, calls):
    policy=logistics._pool(state)['cities'][source.id]['policy']
    absent=game._march_ids(state)
    present=logistics._present_count(game,state,source,absent=absent)
    r=dict(kind='shadow', present=present, absent=[i for i in source.roster.officer_ids if i in absent],
           retention=policy['reserve_officers'], departure_room=max(0,present-policy['reserve_officers']),
           books=command_books.remaining(state,source.owner), policy=deepcopy(policy),
           posts=deepcopy(domestic.appointments(state,source.owner)), selection_grain=None, service_grain=None,
           route=None,service_route=None,chosen=[],actual_creation='not_executed')
    def stop(reason):
        return dict(r,status='infeasible',first_block=reason)
    if not command_books.can_spend(state,source.owner,'transfer'):return stop('books')
    if state.phase not in ('city','ai'):return stop('phase')
    calls.append('_target')
    target=logistics._target(game,state,source,policy)
    r['target']=target.id if target else None
    if not target or target.owner!=source.owner or target.id==source.id:return stop('target')
    inbound=sum(len(m['officers']) for m in state.extension['travel']['marches']
                if m['kind']=='transfer' and m['target']==target.id and m['owner']==source.owner)
    occupancy=game._city_occupancy(state,target)
    wanted=max(0,policy['target_officers']-occupancy-inbound)
    room=game.catalog.rules.city_officer_capacity-occupancy-inbound
    slots=min(3,wanted,room,r['departure_room'])
    r.update(wanted=wanted,room=room,inbound=inbound,slots=slots)
    if slots<1:return stop('slots')
    calls.append('_safe_quote')
    selected=logistics._safe_quote(game,state,source,target,policy)
    if not selected:return stop('safe_route')
    mode,_=selected
    quote=game._travel_path(state,source.id,target.id,source.owner,mode)
    r['route']=quote
    if not quote or logistics._dangerous(quote,policy):return stop('route_risk')
    chosen=r['chosen']
    candidates=sorted(logistics._eligible(game,state,source),key=lambda i:(-state.officers[i].profile.martial_strength,logistics._key(i)))
    r['eligible']=candidates
    r['selection_quotes']=[]
    for i in candidates:
        if len(chosen)>=slots:break
        calls.append('_rations')
        cost=logistics._rations(game,state,quote,[*chosen,i],dict(reserves=0))
        r['selection_quotes'].append([i,cost])
        if cost<=max(0,source.grain-policy['reserve_grain']):
            chosen.append(i)
            r['selection_grain']=cost
    if not chosen:return stop('crew_or_rations')
    require(not absent.intersection(chosen) and occupancy+len(chosen)<=game.catalog.rules.city_officer_capacity,'service eligibility')
    calls.append('service_path')
    route=game._travel_path(state,source.id,target.id,source.owner,mode,adjacent=False,officers=chosen)
    r['service_route']=route
    if not route:return stop('service_route')
    stock=staging_supply.available(state,source) if army_ration_budget.supported(state) else source.grain
    calls.append('estimate:ordinary')
    r.update(service_grain=march_supply.estimate(state,chosen,route,game=game,ordinary=True,stock=stock),
             available_stock=stock,troops=sum(state.officers[i].troops for i in chosen))
    return stop('service_stock') if stock<r['service_grain'] else dict(r,status='feasible',first_block=None)


def shadow(catalog, detached, key):
    bindings()
    game=HeadlessCampaign(deepcopy(catalog),record_journal=False)
    state=deepcopy(detached)
    game.state=state
    def signature():
        return dict(world=digest(game.to_dict(state)),catalog=digest(game.catalog.data),
                    rng=[state.rng.state,state.rng.draws],events=digest(state.extension['events']))
    before=signature()
    calls=[]
    with ExitStack() as guard, grain_units.using(state):
        for obj,name in [(SeedRng,'next'),(game,'command'),(game,'_queue_march'),(game,'_complete_turn'),
                         (game,'load_save'),(game,'_end_turn'),(game,'_ai'),(game,'_arrivals'),(game,'_emit_event'),(logistics,'dispatch'),(logistics,'_auto_transfer_city'),
                         (regional_market,'procure'),(regional_market,'start'),(command_books,'spend')]:
            guard.enter_context(patch.object(obj,name,side_effect=AssertionError('Forbidden shadow call '+name)))
        result=transfer(game,state,state.cities[key],calls)
    after=signature()
    require(before==after and not hasattr(game,'_ai_routes'),'shadow pollution')
    return dict(result=result,before=before,after=after,queries=calls)
