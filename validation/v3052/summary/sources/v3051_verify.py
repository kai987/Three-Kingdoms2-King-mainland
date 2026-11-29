"""Recompute V3051 receipts and outstanding duties from ordered evidence, not the game."""
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from v305_verify import check, compare, csv_file, events, read_json, read_save, verify_run


def save(output, value):
    import json
    output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def unit_key(owner, kind, ident):
    return f'{owner}:{kind}:{ident}'


def receipt_outstanding(path, before, end):
    keys=('route_safety','logistics','travel')
    initial={key:before['extension'][key] for key in keys if key in before['extension']}
    final={key:end['extension'][key] for key in keys if key in end['extension']}
    road_initial=initial.get('route_safety',{})
    road_final=final.get('route_safety',{})
    opening=road_initial.get('episodes',{})
    requests={key:dict(value) for key,value in opening.items()}
    received=defaultdict(list)
    dispatched=defaultdict(list)
    following={}
    latest_meal={}
    restored=defaultdict(list)
    departures={}
    terminal={}
    decisions=[]
    first_filter={}
    first_blockers={}
    episode_missions={}
    after_units={}
    books={}
    progress=defaultdict(list)
    postings=defaultdict(list)
    for row in events(path):
        role=row['kind']
        if role=='road_request':
            key=row['episode']
            check(key not in requests,('duplicate original demand',row))
            requests[key]={field:row[field] for field in ('issued','deadline','required','attempts','delivered','timely')}
        elif role=='road_assessment':
            key=row['episode']
            check(requests[key]['deadline']==row['deadline'] and requests[key]['required']==row['original'],row)
            following[key]=row
            first_blockers.setdefault(key,row.get('blockers'))
        elif role=='road_donor_filter':
            first_filter.setdefault((row['episode'],row['donor'],row['road']),row)
        elif role=='road_order':
            key=row['episode']
            check(requests[key]['deadline']==row['deadline'],row)
            dispatched[key].append(row)
            episode_missions[row['mission'] if 'mission' in row else row['id']]=key
        elif role=='road_handoff':
            key=row['episode']
            check(episode_missions.get(row['mission'],key)==key,row)
            received[key].append(row)
        elif role=='unit_meal_settled':
            key=unit_key(row['owner'],row['unit_kind'],row['unit_id'])
            if key in requests:
                latest_meal[key]=row
                refill=row.get('refill')
                if refill and refill.get('actual_received_grain',0):
                    restored[key].append(dict(tick=row['tick'],grain=refill['actual_received_grain'],
                                              city=refill.get('city',row['current_city'])))
        elif role=='convoy_departure':
            check(row['id'] not in departures,('duplicate convoy departure',row))
            departures[row['id']]=row
        elif role=='convoy_terminal':
            check(row['id'] not in terminal,('duplicate terminal convoy',row))
            terminal[row['id']]=row
        elif role=='road_safety_decision':
            decisions.append(row)
        elif role=='command_assets':
            after_units={unit_key(item['owner'],item['unit_kind'],item['unit_id']):item for item in row['units']}
        elif role=='focused_position' and row['unit_kind']=='convoy':
            progress[row['unit_id']].append(row)
        elif role=='book_spend' and row['action']=='dispatch_transport':
            books.setdefault((row['commit'],row['owner'],row['city']),[]).append(row)
        elif role=='warehouse_posting':
            postings[row['commit']].append(row)
    clock=(end['turn']-1)*10
    pending={**road_final.get('missions',{}),
             **{str(row['id']):row for row in road_final.get('history',[])}}
    demands=[]
    for key,record in sorted(requests.items()):
        owner,kind,string=key.split(':')
        ident=int(string)
        current=after_units.get(key)
        match=road_final.get('episodes',{}).get(key)
        collected=received[key]
        paid=record['delivered']+sum(row['grain'] for row in collected)
        on_time=record['timely']+sum(row['timely'] for row in collected)
        attempts=record['attempts']+len(dispatched[key])
        if match:
            check((match['required'],match['deadline'],match['delivered'],match['timely'],match['attempts'])==
                  (record['required'],record['deadline'],paid,on_time,attempts),('demand accounting',key))
        own_terminal=terminal.get(ident) if kind=='convoy' else None
        meal=latest_meal.get(key,{})
        if own_terminal and own_terminal['owner']==owner:
            target_status=own_terminal['outcome']
        elif current:
            target_status='returning' if current['state']=='returning' or meal.get('retreat_requested') else current['state']
        else:
            target_status='left_queue_outcome_unconfirmed'
        due=clock>=record['deadline']
        demand_status=('covered_by_road' if paid>=record['required'] else 'partial_road' if paid else
                       'expired_without_road' if due else 'unexpired_without_road')
        other=restored[key]
        if other and not paid:
            # A receipt is known. Sufficiency for a past forecast is unknown.
            demand_status+=';actual_other_supply_seen'
        duties=[dict(mission=task['id'],phase=task['phase'],sender=task['sender'],returned=task['returned'],
                     handoff=task['handoff'],reusable_turn=task['reusable_turn'])
                for task in pending.values() if task['episode']==key]
        demands.append(dict(episode=key,issued=record['issued'],deadline=record['deadline'],
            observed_until=clock,waited=max(0,clock-record['issued']),due=due,forecast_at_issue=record['required'],
            untouched_forecast_balance=max(0,record['required']-paid),road_paid=paid,road_timely=on_time,
            requested_now=following.get(key,{}).get('required_now'),attempts=attempts,
            status=demand_status,target_status=target_status,last_actual_meal_shortage=meal.get('missing_grain'),
            latest_bag=current['bag'] if current else None, latest_cargo=current['cargo'] if current else None,
            latest_city=current['city'] if current else None, latest_work=current['work'] if current else None,
            latest_journey_losses=current['losses'] if current else None,
            other_refill_receipts=other,first_blockers=first_blockers.get(key),
            first_donor_checks=[entry for (episode,_,_),entry in first_filter.items() if episode==key],duties=duties))
    responsibilities=[]
    active=road_final.get('missions',{})
    cooldown=final['logistics']['receipts']
    for number,task in pending.items():
        row=after_units.get(unit_key(task['owner'],'convoy',task['sender']))
        returned=task['returned']
        if number in active or returned and returned['city'] and task['reusable_turn']>end['turn']:
            departure=departures.get(task['sender'],{})
            ids=(row['officers'] if row else returned.get('officers',departure.get('officers',[])) if returned else [])
            responsibilities.append(dict(mission=task['id'],episode=task['episode'],sender=task['sender'],
                phase=task['phase'] if number in active else 'cooldown',officers=ids,unit=row,returned=returned,
                cooldown={str(ident):cooldown[str(ident)] for ident in ids if str(ident) in cooldown},
                remaining_occupation_days=max(0,clock-task['created']),reusable_turn=task['reusable_turn']))
    matched=[]
    for row in decisions:
        ident=row['unit_id']
        if row['executed'] and row['action']=='receive_here':
            receipt=terminal.get(ident)
            check(receipt and receipt['end_tick']==row['tick'] and receipt['city']==row['position']
                  and receipt['commit']==row['commit'] and receipt['received_officers']==row['officers'],
                  ('local safety receive lacks actual receipt',row,receipt))
        elif row['executed'] and row['action']=='start_return':
            receipt=terminal.get(ident)
        else:
            receipt=None
        if row['action'] not in ('delegate','keep_return') and row['executed']:
            matched.append(dict(row,terminal=receipt))
    return dict(requests=demands,open_responsibilities=responsibilities,decisions=decisions,
                executed_decisions=matched,departures=departures,terminal=terminal,
                progress=progress,books=books,postings=postings,units=after_units)


def escort_reuse(folder, dataset, after):
    data=read_json(folder/'reuse.json')
    new=data['new_convoy']
    old=data['old_convoy']
    role=data['officer']
    departure=dataset['departures'][new]
    early=next(row for row in data['choices'] if row['stage']=='early_rejected')
    expiry=next(row for row in data['choices'] if row['stage']=='expiry')
    check(departure['officers']==[role] and departure['source']==data['source'] and new!=old,
          ('identity changed',data,departure))
    check(early['unchanged'] and early['before']['cooldown']==expiry['before']['turn']
          and expiry['before']['cooldown'] is None and early['before']['turn']+1==expiry['before']['turn'],data)
    check(len(dataset['books'][departure['commit'],departure['owner'],departure['source']])==1,
          ('new transport book',departure))
    after_units=dataset['units']
    result=after_units.get(unit_key(departure['owner'],'convoy',new)) or dataset['terminal'].get(new)
    moves=[row for row in dataset['progress'][new] if row['work']>0 and row['consumed']>0]
    check(moves and result and departure['cargo']['grain']>0 and departure['rations']>0,
          ('no real movement or meals',departure,result))
    return dict(run=folder.name,officer=role,source=data['source'],target=departure['target'],
        old_convoy=old,new_convoy=new,departure=departure['turn'],carry=departure['cargo']['grain'],
        rations=departure['rations'],first_movement=moves[0]['clock'],turn_end=after['turn'],result=result)


def collect(root, case_list, folder):
    results=[]
    requests=[]
    open_duties=[]
    actions=[]
    ends=[]
    reuse=[]
    for row in case_list:
        case=row['case']
        run=case['id']
        score,_=verify_run(root,row)
        directory=root/run
        before,_,_=read_save(directory/'opening.save.json.gz')
        after,_,_=read_save(directory/'terminal.save.json.gz')
        records=receipt_outstanding(directory/'events.jsonl.gz',before,after)
        for data,target in (('requests',requests),('open_responsibilities',open_duties),('executed_decisions',actions)):
            target.extend(dict(run=run,**event) for event in records[data])
        if (directory/'decision.json').exists():
            decision=read_json(directory/'decision.json')
            spec=case['entry']
            cursor=[event for event in records['decisions'] if event['unit_id']==spec['id']
                    and event['owner']==spec['owner'] and event['tick']==spec['tick']]
            check(len(cursor)==1,case)
            closure=records['terminal'].get(spec['id'])
            ends.append(dict(run=run,scenario=case['scenario'],ai=case['strategy'],variant=case['variant'],
                before=decision,action=cursor[0],terminal=closure,final_open=records['units'].get(
                    unit_key(spec['owner'],'convoy',spec['id'])),stats=score))
        if (directory/'reuse.json').exists():
            reuse.append(escort_reuse(directory,records,after))
        results.append(score)
    folder.mkdir(parents=True,exist_ok=True)
    csv_file(folder/'scenario-scores.csv',results)
    csv_file(folder/'road-demand-endpoints.csv',requests,headers=('run','episode'))
    csv_file(folder/'road-duty-endpoints.csv',open_duties,headers=('run','mission'))
    save(folder/'safety-actions.json',actions)
    save(folder/'same-state-branches.json',ends)
    save(folder/'escort-reuse.json',reuse)
    return results


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('evidence',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--reference',type=Path)
    parser.add_argument('--rules',type=Path)
    args=parser.parse_args()
    runs=read_json(args.evidence/'completed.json')
    scores=collect(args.evidence,runs,args.output)
    if args.reference:
        old=read_json(args.reference/'completed.json')
        previous=collect(args.reference,old,args.output/'reference')
        baseline=[row for row in previous if row['group']=='B0']
        pairs,alerts=compare([*baseline,*scores],read_json(args.rules))
        csv_file(args.output/'pairwise.csv',pairs)
        csv_file(args.output/'balance-alerts.csv',alerts,headers=('scenario','seed','strategy','baseline','candidate'))
    print(f'{len(scores)} runs independently reconciled')


if __name__=='__main__':
    main()
