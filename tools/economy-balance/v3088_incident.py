"""Trace convoy 260 using the live settlement, route and rescue functions."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import command_books, grain_units, logistics, march_supply, route_safety, transport_capacity
from remake import transport_coordination, transport_emergency as emergency, winter_forecast, winter_transport
from remake.campaign import digest
from v3081_observe import engine
from v3086_replay import opportunity, unit
from v3086_results import read
from v3087_incident import position, reprice
from v308_pairs import write


def warehouses(game, state, row):
    records = {}
    for key in ('donglai', 'liaodong', 'xuantu', 'beihai'):
        city = state.cities[key]
        records[key] = dict(owner=city.owner, grain=city.grain,
            drawable=emergency.stock(game,state,city) if city.owner==row['owner'] else 0,
            roster_count=len(city.roster.officer_ids), escort_in_city=[i for i in row['officers'] if i in city.roster.officer_ids],
            can_receive=emergency.can_receive(game,state,row,city))
    return records


def direction(game, state, row):
    src, dst = state.cities[row['source']], state.cities[row['original_target']]
    outbound = row['journeys'][0]['quote']
    back = logistics.convoy_return(game,state,src,dst,row['route_policy'])
    assert back
    forward = winter_forecast.estimate(game,state,outbound)
    reverse = winter_forecast.estimate(game,state,back[1],start_in=forward['expected_arrival_days'])
    outward, inward, total = winter_transport.seasonal_meals(state,row['officers'],forward,reverse)
    return dict(out=outbound['path'],back=back[1]['path'],out_base_days=outbound['days'],back_base_days=back[1]['days'],
        out_forecast=forward,back_forecast=reverse,out_meal=outward,back_meal=inward,total_with_safety=total,
        live_round_trip=logistics.escort_rations(game,state,row['officers'],outbound,back[1]))


def audit(inputs, out):
    game = engine('227-02')
    game.load_save(read(inputs/'turn-125.json.gz'),0)
    reference={r['step']:r for r in read(inputs/'matched.json')}
    days=[]; prices=[]; stages=[]; events=[]; windows=[]
    start, stop = 125, 180
    original_day = logistics.advance_supply
    original_dispatch = logistics.dispatch
    original_unload = logistics._unload
    begin_journey = logistics._begin_journey
    original_capture = game._emit_event
    original_ai = route_safety.open_ai
    original_scheduler = transport_coordination.run

    def price(g,state,row,label):
        point=reprice(g,state,row)
        point.update(phase=label,warehouses=warehouses(g,state,row))
        prices.append(point)

    def launch(g,state,payload,owner,**kw):
        selected=(state.extension['logistics']['next_id']==260 and payload.get('source')=='donglai'
                  and payload.get('target')=='xuantu')
        if selected:
            donor=state.cities['donglai']
            before=dict(grain=donor.grain,books=command_books.remaining(state,owner),
                        roster=donor.roster.officer_ids[:])
        row=original_dispatch(g,state,payload,owner,**kw)
        if selected and row['id']==260:
            state_after=warehouses(g,state,row)
            stages.append(dict(phase='dispatch',at=position(g,state,row),before=before,after=state_after,
                books_after=command_books.remaining(state,owner),quote=direction(g,state,row)))
        return row

    def unload(g,state,row,target):
        if row['id']!=260:return original_unload(g,state,row,target)
        before=position(g,state,row);stock=target.grain
        result=original_unload(g,state,row,target)
        stages.append(dict(phase='unload',before=before,after=position(g,state,row),
                           city_before=stock,city_after=target.grain,ledger=deepcopy(row['cargo_ledger'])))
        return result

    def journey(g,state,row,here,target,mode,quote,**kw):
        if row['id']!=260:
            return begin_journey(g,state,row,here,target,mode,quote,**kw)
        before=position(g,state,row)
        bag=row['journeys'][-1]['supply']
        cost=winter_transport.protected_cost(g,state,quote,emergency.convoy_units(state,row),credit=bag['credit_units'])
        accepted=begin_journey(g,state,row,here,target,mode,quote,**kw)
        stages.append(dict(phase='return_quote',before=before,after=position(g,state,row),path=quote['path'],
                           base_days=quote['days'],prepaid=kw.get('prepaid'),live_cost=cost,accepted=accepted))
        return accepted

    def record_day(g,state,row,*args,**kw):
        if row['id']!=260:return original_day(g,state,row,*args,**kw)
        before=position(g,state,row)
        if before['here'] and row['delivery_done'] and state.cities[before['here']].owner!=row['owner']:
            price(g,state,row,'before_wait_day' if row['status']=='waiting' else 'before_settlement_day')
        leg=row['journeys'][-1]
        book=leg['supply']; spent=book['consumed']; lost=book['lost']
        result=original_day(g,state,row,*args,**kw)
        after=position(g,state,row)
        days.append(dict(tick=kw['absolute_tick'],index=len(row['journeys']),before=before,after=after,
                         paid=book['consumed']-spent,lost=book['lost']-lost))
        if after['here'] and after['here']!=before['here']:
            price(g,state,row,'physical_arrival')
        return result

    def capture(state,kind,**data):
        result=original_capture(state,kind,**data)
        if kind=='city_captured' and any(k in ('donglai','beihai','liaodong','xuantu') for k in data.get('city_ids',[])):
            row=unit(state,260)
            if row:
                events.append(dict(kind=kind,data=deepcopy(data),event_id=state.extension['events']['items'][-1]['id'],
                                   at=position(game,state,row)))
                price(game,state,row,'city_captured')
                if row['status']=='waiting':
                    windows.append(opportunity(game,state,row,'capture_'+data['city_ids'][0]))
        return result

    def inspect(g,state,owner,phase):
        if owner!='wei':return
        row=unit(state,260)
        if row and row['status']=='waiting':
            windows.append(opportunity(g,state,row,phase))
            price(g,state,row,phase)

    def ai(g,state,owner):
        inspect(g,state,owner,'road_ai')
        return original_ai(g,state,owner)

    def scheduler(g,state,owner,phase):
        inspect(g,state,owner,'scheduler_'+phase)
        return original_scheduler(g,state,owner,phase)

    out.mkdir(parents=True,exist_ok=False)
    with ExitStack() as hooks:
        for obj,name,fn in [(logistics,'dispatch',launch),(logistics,'advance_supply',record_day),
                              (logistics,'_begin_journey',journey),(logistics,'_unload',unload),(game,'_emit_event',capture),
                              (route_safety,'open_ai',ai),(transport_coordination,'run',scheduler)]:
            hooks.enter_context(patch.object(obj,name,fn))
        for step in range(start+1,stop+1):
            game.command('observe_turn',{},game.revision)
            state=game.state
            world=game.to_dict()
            assert digest(world)==reference[step]['world'] and world['rng']==reference[step]['rng'], step
            row=unit(state,260)
            if row:
                with grain_units.using(state):
                    if row['status']=='waiting':
                        inspect(game,state,row['owner'],'settled')
                    elif march_supply.current_city(row['journeys'][-1]):
                        price(game,state,row,'turn_end')
    for name,rows in [('days',days),('prices',prices),('windows',windows)]:
        write(out/(name+'.json.gz'),rows)
    row=unit(game.state,260)
    to_json(out/'events.json',events)
    to_json(out/'stages.json',stages)
    to_json(out/'end.json',dict(position=position(game,game.state,row),receipt=logistics.grain_receipt(row),
                               valid_receipt=logistics.valid_grain_receipt(logistics.grain_receipt(row)),
                               books=[j['supply'] for j in row['journeys']],matched=stop-start))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    audit(args.input,args.output)
