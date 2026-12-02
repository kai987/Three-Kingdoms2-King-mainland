"""Observe the capture, physical return nodes and live offers on the original campaign."""
import argparse
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import grain_units, logistics, march_supply
from remake import transport_emergency as emergency, winter_travel, winter_weather
from remake.campaign import digest
from v3081_observe import engine
from v3086_replay import unit
from v3086_results import read


def position(game, state, row):
    leg=row['journeys'][-1]
    bag=leg['supply']
    return dict(clock=bag['clock_tick'],turn=state.turn,calendar=[state.year,state.month,state.day],
        home_owner=state.cities[row['source']].owner,owner=row['owner'],id=row['id'],status=row['status'],
        here=march_supply.current_city(leg),previous=march_supply.last_city(leg),next=march_supply.next_city(leg),
        route=leg['quote']['path'][:],leg_days=[r['days'] for r in leg['quote']['routes']],
        progress=bag['route_days'],work=winter_travel.work(bag),bag=bag['remaining'],credit=bag['credit_units'],
        officers=row['officers'][:],cargo=dict(row['cargo']),delivered=dict(row['delivered']),
        disposition=row['reason'],journeys=len(row['journeys']))


def reprice(game,state,row):
    p=position(game,state,row)
    here=p['here']
    if here is None:
        return dict(at=p,result='between_nodes',options=None)
    owner=row['owner']
    local=state.cities[here]
    receivers=sorted(city.id for city in state.cities.values() if emergency.can_receive(game,state,row,city))
    review=emergency.Review(game,state)
    choices=review.options(row,here,receivers)
    lawful=emergency.stock(game,state,local) if local.owner==owner else 0
    funds=emergency.available(row)+lawful
    staged=review.staged(row,here,choices,funds,review.access_signature(owner))[0] if choices else None
    quotes=[]
    for opt in sorted(choices,key=emergency.option_rank):
        path=opt.quote.route
        quotes.append(dict(receiver=opt.final,path=path['path'],route_ids=[leg['id'] for leg in path['routes']],
            forecast_days=opt.quote.days,weight=opt.quote.weight,components=opt.budget._asdict(),
            total=opt.budget.total,shortfall=max(0,opt.budget.total-funds),
            travel_only=opt.budget.outbound+opt.budget.wait))
    return dict(at=p,result='node',local_owner=local.owner,local_warehouse=local.grain,local_drawable=lawful,
        funds=funds,local_reception=here in receivers,receivers=receivers,allowed=sorted(review.allowed(owner)),
        weather_tick=state.extension[winter_weather.POOL]['tick'],weather_conditions=review.conditions,
        route_policy=dict(row['route_policy']),journey_limit=logistics.RULES['max_journeys'],
        options=quotes,staged_target=staged.target if staged else None)


def run(inputs,out,mode):
    g=engine('227-02')
    g.load_save(read(inputs/'turn-407.json.gz'),0)
    events=[];days=[];prices=[];worlds=[]
    base_advance=logistics.advance_supply
    base_emit=g._emit_event

    def advance(game,state,row,*args,**kwargs):
        if row['id']!=1638:
            return base_advance(game,state,row,*args,**kwargs)
        before=position(game,state,row)
        result=base_advance(game,state,row,*args,**kwargs)
        after=position(game,state,row)
        days.append(dict(tick=kwargs['absolute_tick'],before=before,after=after,spent=result))
        if (after['here'] is not None and after['here']!=before['here'] and row['delivery_done']):
            prices.append(dict(boundary='arrival',**reprice(game,state,row)))
        return result

    def emitted(state,kind,**values):
        result=base_emit(state,kind,**values)
        if kind=='city_captured' and values.get('city_ids')==['yiyang']:
            row=unit(state,1638)
            events.append(dict(kind=kind,battle=state.battle['id'],phase=state.phase,
                event_id=state.extension['events']['items'][-1]['id'],details=values['details'],factions=values['factions'],
                at=position(g,state,row)))
            prices.append(dict(boundary='ownership_change',**reprice(g,state,row)))
        return result

    for step in range(408,412):
        with ExitStack() as stack:
            stack.enter_context(patch.object(logistics,'advance_supply',advance))
            base_emit=g._emit_event
            stack.enter_context(patch.object(g,'_emit_event',emitted))
            g.command('observe_turn',{},g.revision)
        world=g.to_dict()
        from remake.campaign import verified_save_content
        archived=verified_save_content(read(inputs/f'turn-{step}.json.gz'))['state']
        assert digest(world)==digest(archived) and world['rng']==archived['rng']
        row=unit(g.state,1638)
        with grain_units.using(g.state):
            prices.append(dict(boundary='turn_end',**reprice(g,g.state,row)))
        save=g.export_save(compact=mode!='plain')
        worlds.append(dict(step=step,world=digest(world),rng=world['rng'],checksum=g.export_save()['checksum']))
        if mode!='continuous':
            g=engine('227-02')
            g.load_save(save,0)
            assert digest(g.to_dict())==worlds[-1]['world']
    data=dict(events=events,days=days,prices=prices,worlds=worlds)
    to_json(out/(mode+'.json'),data)
    return data


def execute(inputs,out):
    out.mkdir(parents=True,exist_ok=False)
    record=run(inputs,out,'continuous')
    for mode in ('compact','plain'):
        assert run(inputs,out,mode)==record
    event,=record['events']
    after=[p for p in record['prices'] if p['at']['clock']>=event['at']['clock'] and
           p['at']['home_owner']!=p['at']['owner']]
    arrival=next(x for x in after if x['boundary']=='arrival')
    choice=min(arrival['options'],key=lambda q:q['total'])
    assert event['at']['here'] is None and event['at']['next']==arrival['at']['here']=='yiyang'
    assert arrival['local_drawable']==0 and not arrival['local_reception']
    assert all(p['staged_target'] is None and all(q['travel_only']>p['funds'] for q in p['options'])
               for p in after if p['result']=='node'), 'Inspect a potentially funded option before releasing'
    to_json(out/'gate.json',dict(event=event,first_node=arrival['at'],physical_tick=arrival['at']['clock'],
        offered_paths=len(arrival['options']),least_cost=choice,drawable=arrival['funds'],
        admissible=sum(q['shortfall']==0 for q in arrival['options']),staged=arrival['staged_target'],
        minimum_excluding_safety=min(q['travel_only'] for q in arrival['options']),
        rng_and_reloads_match=True))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args();execute(args.inputs,args.output)
