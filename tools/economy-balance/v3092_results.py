"""Independently reconcile daily meals, city payments, and actual return receipts."""
import argparse
from collections import Counter
from pathlib import Path
from common import to_csv
from remake.campaign import verified_save_content
from v3086_results import read
from v3092_inputs import SPEC

RETURN_START = ('return_successor','battle_return_departed')
RECEIVED = ('retreat_received','city_received')


def summarize(events, terminal, changes):
    active={}
    missions=[]
    for r in events:
        if r['event']=='movement':
            ident=r['unit_id']
            if r['action'] in RETURN_START and ident not in active:
                trip=dict(id=ident,birth=r['birth_turn'],owner=r['owner'],departure=r['event_turn'],
                          source=r['journey_source'],home=r['target'],eta=r['eta'],path=r['path'],
                          departed=sum(p['troops'] for p in r['people']),due=0,paid=0,missing=0,hunger_losses=0,
                          waiting_days=0,donor_draws={},last=r['action'],actual_city=None,arrival=None,
                          received=None,late_days=None,stored=None,last_tick=r['tick'])
                missions.append(trip)
                active[ident]=trip
            if ident in active:
                trip=active[ident]
                trip['last']=r['action']
                if r['action'] in RECEIVED:
                    trip.update(actual_city=r['city'],arrival=r['event_turn'],received=sum(p['troops'] for p in r['people']),
                                late_days=max(0,r['event_turn']-trip['eta'])*10,stored=r['stored_grain'])
                    del active[ident]
        elif r['event']=='ration' and r['unit_id'] in active and r['unit_status'] in ('returning','waiting'):
            trip=active[r['unit_id']]
            assert r['required_grain']==r['paid_grain']+r['missing_grain']
            trip['due']+=r['required_grain']
            trip['paid']+=r['paid_grain']
            trip['missing']+=r['missing_grain']
            trip['hunger_losses']+=r['losses']
            trip['waiting_days']+=r['unit_status']=='waiting'
            trip['last_tick']=r['tick']
            draw=(r['refill'] or {}).get('actual_received_grain',0)
            if draw:
                d=trip['donor_draws']
                d[r['current_city']]=d.get(r['current_city'],0)+draw
    for c in changes:
        if c['load']:
            t=next(m for m in missions if m['id']==c['unit'] and m['departure']<=c['turn'])
            t['donor_draws'][c['source']]=t['donor_draws'].get(c['source'],0)+c['load']
    open_rows={r['id']:r for r in verified_save_content(terminal)['state']['extension']['travel']['marches']}
    for t in missions:
        live=open_rows.get(t['id'])
        t['outcome']=('original_receiver' if t['actual_city']==t['home'] else 'other_receiver') if t['arrival'] else (
            'still_'+live['status'] if live else t['last']+'_without_city_receipt')
    return missions


def fixed(root,out):
    cases,legs,days,receipts,stocks,relief,exits=[],[],[],[],[],[],[]
    for c in SPEC['cases']:
        name=c['name']
        baseline=root/'fixed'/name/'normal'
        base=read(baseline/'run.json')
        boundary=read(root/'boundaries'/(name+'.json'))
        for b in boundary:
            if 'offers' in b:
                relief.append(dict(case=name,**b))
            else:
                stocks.append(dict(case=name,stage=b['stage'],city=b['source'],turn=b['turn'],
                    offered=b['start_store']['available'],raw=b['start_store']['warehouse'],meal=b['start_store']['meal'],
                    booked=b['start_store']['staging']+b['start_store']['other_promises'],
                    actual_budget=b.get('actual_allowed_stock'),route=b['reason'],nearest=b['nearest_by_days']))
        for policy in ('normal','refill','route'):
            folder=root/'fixed'/name/policy
            run=read(folder/'run.json'); options=read(folder/'quotes.json.gz')
            q,=options
            events=read(folder/'events.json.gz')
            trips=summarize(events,read(folder/'terminal.json.gz'),run['changes'])
            trip,=[t for t in trips if t['id']==c['id'] and t['departure']==c['decision']]
            assert q['world']==read(baseline/'quotes.json.gz')[0]['world']
            if not run['changes']:
                assert run['turns']==base['turns']
            m=[r for r in events if r['event']=='ration' and r['unit_status']=='returning'
                                      and r['journey_start']==c['decision']]
            stops={}
            for r in m:
                leg=r['next_physical_city']
                s=stops.setdefault(leg,Counter())
                s.update(days=1,due=r['required_grain'],paid=r['paid_grain'],missing=r['missing_grain'],losses=r['losses'])
                if policy=='normal':
                    days.append(dict(case=name,day=r['tick'],turn=r['event_turn'],leg_to=leg,city=r['current_city'],
                        next_node=r['next_legal_supply_node'],due=r['required_grain'],paid=r['paid_grain'],
                        missing=r['missing_grain'],lost=r['losses'],bag_after=r['remaining_rations'],refill=r['refill']))
                    if (r['refill'] or {}).get('actual_received_grain'):
                        next_bill = next((b for b in events if b['event']=='city' and b['city']==r['current_city']
                                          and b['settlement_tick']>=r['tick']), None)
                        window_bills = [b for b in events if b['event']=='city' and b['city']==r['current_city']
                                        and q['tick']<b['settlement_tick']<=(trip['arrival'] or c['end'])*10]
                        receipts.append(dict(case=name,city=r['current_city'],day=r['tick'],
                           next_meal=next_bill['settlement_tick'] if next_bill else None,
                           next_due=next_bill['required_grain'] if next_bill else None,
                           next_paid=next_bill['paid_grain'] if next_bill else None,
                           donor_window_unpaid=sum(b['missing_grain'] for b in window_bills),**r['refill']))
            assert sum(x['losses'] for x in stops.values())==trip['hunger_losses']==trip['departed']-trip['received']
            first=next(r for r in m if r['hunger_day'])
            near=q['nearest_by_days']; origin=q['start_store']
            cases.append(dict(case=name,policy=policy,decision_tick=q['tick'],starting_city=q['source'],
                starting_owner=origin['owner'],army=q['owner'],bag=q['bag'],store=origin['warehouse'],
                start_available=origin['available'],first_store=near['city'],first_store_days=near['days'],
                first_store_available=near['available'],first_leg_food=near['need'],first_leg_gap=near['missing'],
                first_unpaid_day=first['tick'],first_due=first['required_grain'],first_paid=first['paid_grain'],
                alternative=q['reason'],changed=bool(run['changes']),**trip))
            if policy=='normal':
                legs.extend(dict(case=name,to=key,**v) for key,v in stops.items())
                exits.extend(dict(case=name,**e) for e in q['exits'])
    for name,rows in [('fixed-returns',cases),('segment-meals',legs),('daily-rations',days),('city-refills',receipts),
                      ('later-node-quotes',stocks),('relief-availability',relief),('first-exits',exits)]:
        to_csv(out/(name+'.csv'),rows)


def independent(root,out):
    aggregate,paired,city_bills,all_trips,policy_bills=[],[],[],[],[]
    for opening in sorted((root/'holdouts').iterdir()):
        plain=read(opening/'plain/run.json')['turns']
        normal=read(opening/'normal/run.json')
        base_events=read(opening/'normal/events.json.gz')
        base_quotes=read(opening/'normal/quotes.json.gz')
        policies = ['normal','refill','route','route-only','primary-load','all-routes']
        policies.extend(sorted(d.name for d in opening.glob('route-only-*-*')))
        for policy in policies:
            d=opening/policy
            run=read(d/'run.json')
            quotes=read(d/'quotes.json.gz')
            events=read(d/'events.json.gz')
            trips=summarize(events,read(d/'terminal.json.gz'),run['changes'])
            if not run['changes']:
                assert run['turns']==plain
                assert read(d/'terminal.json.gz')==read(opening/'plain/terminal.json.gz')
            all_trips.extend(dict(case=opening.name,policy=policy,**t) for t in trips)
            city=[r for r in events if r['event']=='city']
            assert all(r['required_grain']==r['paid_grain']+r['missing_grain'] for r in city)
            aggregate.append(dict(case=opening.name,policy=policy,changes=len(run['changes']),returns=len(trips),
                arrivals=sum(t['received'] is not None for t in trips),departed=sum(t['departed'] for t in trips),
                received=sum(t['received'] or 0 for t in trips),open_or_unreceived=sum(t['arrival'] is None for t in trips),
                late=sum(bool(t['late_days']) for t in trips),late_days=sum(t['late_days'] or 0 for t in trips),
                losses=sum(t['hunger_losses'] for t in trips),paid=sum(t['paid'] for t in trips),
                unmet=sum(t['missing'] for t in trips),all_city_due=sum(r['required_grain'] for r in city),
                all_city_missing=sum(r['missing_grain'] for r in city),inconclusive=sum(q['reason']=='search_limit' for q in quotes),
                battles=run['battles'],world=run['turns'][-1]['world']))
            if policy=='all-routes':
                if run['changes']:
                    first=run['changes'][0]
                    assert any(r['world']==first['world'] for r in base_quotes)
                    donor_keys=set()
                    start=(first['turn']-1)*10
                    originals=summarize(base_events,read(opening/'normal/terminal.json.gz'),[])
                    for change in run['changes']:
                        for t in [*trips,*originals]:
                            if (t['id']==change['unit'] and t['home']==change['destination']
                                    and t['departure']<=change['turn'] and (t['arrival'] or plain[-1]['turn'])>=change['turn']):
                                donor_keys.update(t['donor_draws'])
                    for key in sorted(donor_keys):
                        for label,rows in [('baseline',base_events),('all-routes',events)]:
                            meals=[r for r in rows if r['event']=='city' and r['city']==key and start<r['settlement_tick']]
                            policy_bills.append(dict(case=opening.name,mode=label,city=key,after_tick=start,
                                due=sum(r['required_grain'] for r in meals),paid=sum(r['paid_grain'] for r in meals),
                                unpaid=sum(r['missing_grain'] for r in meals)))
                continue
            if policy=='normal':continue
            q=next((q for q in quotes if q['alternative']),None) if policy!='refill' else None
            if run['changes']:
                c,=run['changes']
                q=next(r for r in quotes if r['world']==c['world'])
            if not q:continue
            original=next(r for r in base_quotes if r['world']==q['world'])
            assert q['rng']==original['rng']
            matching=q['unit']
            def from_order(rows, saved, adjustments):
                boundary = next(i for i,r in enumerate(rows) if r['event']=='movement'
                    and r['unit_id']==matching and r['event_turn']==q['turn'] and r['action']=='return_successor'
                    and r['journey_source']==q['source'] and r['target']==q['destination'])
                tail = [r for r in rows[boundary:] if r['event']=='city' or r['unit_id']==matching]
                return summarize(tail,saved,adjustments)[0]
            base=from_order(base_events,read(opening/'normal/terminal.json.gz'),[])
            actual=from_order(events,read(d/'terminal.json.gz'),run['changes'])
            assert (base['departed'],base['birth'],base['home'])==(actual['departed'],actual['birth'],actual['home'])
            donors=sorted(set(base['donor_draws'])|set(actual['donor_draws']))
            through=(max(base['arrival'] or plain[-1]['turn'],actual['arrival'] or plain[-1]['turn']))*10
            for key in donors:
                def bills(rows, end):
                    return sum(r['missing_grain'] for r in rows if r['event']=='city' and r['city']==key
                               and q['tick']<r['settlement_tick']<=end)
                city_bills.append(dict(case=opening.name,policy=policy,unit=matching,city=key,
                    after=q['tick'],through_next_meal=through,original_draw=base['donor_draws'].get(key,0),
                    actual_draw=actual['donor_draws'].get(key,0),original_unpaid=bills(base_events, through),actual_unpaid=bills(events, through),
                    original_unpaid_to_end=bills(base_events,plain[-1]['turn']*10),
                    actual_unpaid_to_end=bills(events,plain[-1]['turn']*10)))
            paired.append(dict(case=opening.name,policy=policy,unit=matching,turn=q['turn'],pair_world=q['world'],
                original_path=base['path'],actual_path=actual['path'],original_eta=base['eta'],
                original_receipt_turn=base['arrival'],receipt_turn=actual['arrival'],original_received=base['received'],
                actual_received=actual['received'],original_received_at=base['actual_city'],actual_received_at=actual['actual_city'],
                departing_strength=actual['departed'],original_hunger=base['hunger_losses'],actual_hunger=actual['hunger_losses'],
                original_consumed=base['paid'],actual_consumed=actual['paid'],extra_consumption=actual['paid']-base['paid'],
                extra_days=10*(actual['arrival']-base['arrival']) if actual['arrival'] and base['arrival'] else None,
                donor_cities=donors))
    to_csv(out/'independent-campaigns.csv',aggregate)
    to_csv(out/'paired-return-receipts.csv',paired)
    to_csv(out/'matched-donor-meals.csv',city_bills)
    to_csv(out/'return-outcomes.csv',all_trips)
    to_csv(out/'whole-policy-donor-meals.csv',policy_bills)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    fixed(a.root,a.out)
    independent(a.root,a.out)
