"""Derive typed demand outcomes from immutable events and terminal saves."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from v305_verify import check, csv_file, events, read_json, read_save, sha
from v3051_verify import receipt_outstanding, save

ADDED={'road_march_transition','road_battle_route_settled','road_candidate_review','road_owner_skipped'}
AUDIT_FIELDS={'event_schema','mode'}
SCHEMA = 'tk2-road-demand-endpoint-v2'
MARCH_RECEIPTS = {'city_received', 'retreat_received', 'settlement_founded', 'faction_surrendered'}
CONVOY_RECEIPTS = {'returned_home', 'received_elsewhere', 'surrender_settlement'}
NON_RECEIVING_CONVOY_ENDS = {'abandoned', 'lost', 'sunk', 'crew_lost', 'no_friendly_city',
                            'road_relief_handoff'}
DECISION_FIELDS={'birth_turn','journey_index','escape_rejected','home_preference'}


def key(owner,kind,ident):
    return f'{owner}:{kind}:{ident}'


def original_events(path):
    for row in events(path):
        kind=row['kind']
        if kind in ADDED or kind=='warehouse_posting':
            continue
        row.pop('sequence',None)
        if kind.startswith('road_'):
            for field in AUDIT_FIELDS:
                row.pop(field,None)
            if kind!='road_safety_decision':
                row.pop('rule',None)
            else:
                for field in DECISION_FIELDS:
                    row.pop(field,None)
                if row.get('custody_rejected')!='local_protected_stock':
                    row.pop('custody_rejected',None)
        yield row


def posting_batches(path):
    batch=defaultdict(list)
    commit=None
    for row in events(path):
        if row['kind']!='warehouse_posting':
            continue
        if commit is not None and row['commit']!=commit:
            yield commit,dict(batch)
            batch.clear()
        commit=row['commit']
        row.pop('sequence')
        row.pop('posting_seq')
        batch[row['city'],row['resource']].append(row)
    if commit is not None:
        yield commit,dict(batch)


def exact_stream(old,new):
    count=0
    for a,b in zip(original_events(old),original_events(new),strict=True):
        check(a==b,('historical action differs',old,count,a,b))
        count+=1
    postings=0
    for (old_commit,a),(new_commit,b) in zip(posting_batches(old),posting_batches(new),strict=True):
        check((old_commit,a)==(new_commit,b),('historical account postings differ',old,old_commit))
        postings+=sum(map(len,a.values()))
    return dict(actions=count,postings_within_account=postings)


def scan(folder):
    by_unit=defaultdict(list)
    battles={}
    meals=defaultdict(list)
    reviews=defaultdict(list)
    skipped=defaultdict(list)
    demands={}
    planner=Counter()
    term={}
    departures={}
    deliveries=defaultdict(list)
    for row in events(folder/'events.jsonl.gz'):
        role=row['kind']
        if role=='road_request':
            episode=row['episode']
            check(episode not in demands,(folder,episode))
            demands[episode]=row
        elif role=='road_march_transition':
            by_unit[row['unit_id']].append(row)
            if row['action']=='return_successor':
                edge=row['predecessor']
                check(edge['unit_id']==row['unit_id'] and edge['journey_index']+1==row['journey_index']
                      and edge['bag']==row['bag'],row)
            if row['action'] in ('retreat_received','city_received','settlement_founded','faction_surrendered'):
                check(row['bag']==row['stored_grain'] and row['discarded_grain']==0,row)
        elif role=='road_battle_route_settled':
            check(row['battle_id'] not in battles,row)
            for receipt in row['settlement']:
                check(receipt['grain']==receipt['stored']+receipt['lost']+receipt.get('in_transit',0),receipt)
            battles[row['battle_id']]=row
        elif role=='road_candidate_review':
            reviews[row['episode']].append(row)
        elif role=='road_owner_skipped':
            skipped[row['owner']].append(row)
        elif role=='unit_meal_settled':
            meals[key(row['owner'],row['unit_kind'],row['unit_id'])].append(row)
        elif role=='road_planner':
            planner.update({field:row[field] for field in ('opportunities','searches','candidates','viable')})
            planner.update(row['rejected'])
        elif role=='convoy_terminal':
            term[row['id']]=row
        elif role=='convoy_departure':
            departures[row['id']]=row
        elif role=='convoy_delivery':
            deliveries[row['id']].append(row)
    return by_unit,battles,meals,reviews,skipped,demands,planner,term,departures,deliveries


def received_city(removal, convoy_end, active):
    """Extract actual city reception from the committed receipt contract."""
    if removal is not None:
        if removal['action'] not in MARCH_RECEIPTS:
            return None,'not_applicable'
        if (removal.get('unit_kind')=='march' and removal.get('city') and 'stored_grain' in removal
                and removal['stored_grain']==removal['bag'] and removal['discarded_grain']==0):
            return removal['city'],'confirmed'
        return None,'unconfirmed'
    if convoy_end is not None:
        if convoy_end['outcome'] in CONVOY_RECEIPTS:
            if (convoy_end.get('city') and isinstance(convoy_end.get('received_officers'),list)
                    and isinstance(convoy_end.get('rations'),dict)):
                return convoy_end['city'],'confirmed'
        elif convoy_end['outcome'] in NON_RECEIVING_CONVOY_ENDS:
            return None,'not_applicable'
        return None,'unconfirmed'
    return (None,'in_transit') if active else (None,'unconfirmed')


def terminal_positions(state):
    positions=defaultdict(list)
    for city,row in state['cities'].items():
        for officer in row['roster']['officer_ids']:
            positions[officer].append(dict(kind='city_roster',id=city,owner=row['owner']))
    for kind,rows in (('march',state['extension']['travel']['marches']),
                      ('convoy',state['extension']['logistics']['convoys'])):
        for row in rows:
            for officer in row['officers']:
                positions[officer].append(dict(kind=kind,id=row['id'],owner=row['owner']))
    if battle:=state.get('battle'):
        for side in ('attackers','defenders'):
            for off in battle[side]:
                positions[off['id']].append(dict(kind='battle',id=battle['id'],side=side))
    return positions


def terminal_people(state, positions, people):
    result=[]
    for item in people:
        ident=item['id'] if isinstance(item,dict) else item
        officer=state['officers'].get(str(ident),{})
        clerk=state['extension'].get('civil_staff',{}).get('people',{}).get(str(ident),{})
        result.append(dict(id=ident,owner=officer.get('faction_id',clerk.get('owner')),
            alive=officer.get('alive'),troops=officer.get('troops'),health=officer.get('health'),
            assignments=positions[ident]))
    return result


def task_delivery(kind,birth,receipt,deliveries):
    destination=birth.get('original_target',birth.get('target'))
    original_receipts=[event for event in deliveries
                       if event['owner']==birth['owner'] and event['target']==destination]
    if kind=='convoy' and original_receipts:
        return 'cargo_delivered',original_receipts
    if kind=='march' and receipt is not None and receipt==destination:
        return 'destination_reached',[]
    return 'not_observed',[]


def lifecycle(folder, original=None):
    start,_,_=read_save(folder/'opening.save.json.gz')
    end,_,_=read_save(folder/'terminal.save.json.gz')
    by_unit,battles,meals,reviews,skipped,demands,planner,term,departures,deliveries=scan(folder)
    positions=terminal_positions(end)
    recorded=receipt_outstanding(folder/'events.jsonl.gz',start,end)
    end_units=recorded['units']
    rows=[]
    for demand in recorded['requests']:
        episode=demand['episode']
        owner,kind,id_string=episode.split(':')
        ident=int(id_string)
        issue=demands[episode]
        trail=by_unit.get(ident,[]) if kind=='march' else []
        birth=(trail[0] if trail and trail[0]['action'] in ('departed','battle_return_departed')
               else departures.get(ident) if kind=='convoy' else None)
        check(birth and birth['owner']==owner and birth['sequence']<=issue['sequence'],(folder,issue,'birth'))
        current=end_units.get(episode)
        case_status=demand['target_status']
        removal=next((row for row in trail if row['tick']>=issue['issued']
            and row['action'] not in ('departed','battle_return_departed','return_successor')),None)
        if current:
            check(removal is None,(episode,removal,current))
        before_battle=None
        relevant_people=[]
        follow=[]
        if removal:
            case_status=removal['action']
            if case_status=='entered_battle':
                before_battle=battles.get(removal['battle_id'])
                if before_battle:
                    involved={officer['id'] for officer in removal['people']}
                    relevant_people=[officer for officer in before_battle['people'] if officer['id'] in involved]
                    check(involved=={p['id'] for p in relevant_people},(episode,removal,before_battle))
                    for successor in sorted({p['successor_march'] for p in relevant_people if p['successor_march']}):
                        path=by_unit[successor]
                        check(path[0]['battle_id']==removal['battle_id'] and
                              path[0]['action']=='battle_return_departed',(episode,path))
                        lookup=key(path[0]['owner'],'march',successor)
                        follow.append(dict(id=successor,birth=path[0],last_transition=path[-1],open=end_units.get(lookup),
                                           hunger_losses=sum(m['losses'] for m in meals[lookup])))
        convoy_receipt=term.get(ident) if kind=='convoy' else None
        if convoy_receipt:
            check(convoy_receipt['owner']==owner,episode)
        if original is not None:
            prev=original[episode]
            check(int(prev['issued'])==demand['issued'] and int(prev['deadline'])==demand['deadline'] and
                  int(prev['forecast_at_issue'])==demand['forecast_at_issue'] and int(prev['road_paid'])==demand['road_paid'],
                  (folder,episode,'historical obligation changed'))
            if prev['target_status']=='left_queue_outcome_unconfirmed':
                check(removal is not None,('Old march still has no attributable exit',episode,folder))
        review=reviews[episode]
        relevant_skips=[item for item in skipped[owner] if issue['issued']<=item['tick']<=issue['deadline']]
        reasons=Counter(r['result'] for item in review for r in item['corridor_entries'])
        reasons.update(r['result'] for item in review for r in item['donors'] if 'result' in r)
        reasons.update(item['short_circuit'] for item in review if item['short_circuit'])
        first=review[0] if review else None
        m=meals[episode]
        receipt,receipt_proof=received_city(removal,convoy_receipt,current is not None)
        event=removal or convoy_receipt or {}
        delivery,delivery_receipts=task_delivery(kind,birth,receipt,deliveries[ident] if kind=='convoy' else [])
        people=birth.get('people',birth.get('officers'))
        rows.append(dict(derived_schema=SCHEMA,run=folder.name,episode=episode,unit_kind=kind,owner=owner,unit_id=ident,
            issued=demand['issued'],deadline=demand['deadline'],first_need=demand['forecast_at_issue'],due=demand['due'],
            latest_assessment=demand['requested_now'],review_count=len(review),first_review=first['tick'] if first else None,
            last_review=review[-1]['tick'] if review else None,reasons=dict(reasons),
            best_legal_candidate=max((r['viable'] for r in review),default=None),
            book_gate_skips=len(relevant_skips),attempts=demand['attempts'],road_received=demand['road_paid'],
            road_received_by_deadline=demand['road_timely'],other_refills=demand['other_refill_receipts'],
            prior_target_status=original[episode]['target_status'] if original is not None else None,
            status=case_status,evidence='direct_transition' if removal or convoy_receipt else
                'committed_terminal_state' if current else 'unconfirmed',
            last_meal_tick=m[-1]['tick'] if m else None,last_meal_missing=demand['last_actual_meal_shortage'],
            demand_state=demand['status'],received_city=receipt,receipt_evidence=receipt_proof,
            event_city=event.get('city'),event_location=event.get('location'),event_commit=event.get('commit'),
            origin_city=birth['source'],event_schema=issue.get('event_schema'),rule=issue.get('rule'),
            origin_task_evidence=delivery,original_delivery_receipts=delivery_receipts,
            terminal_people=terminal_people(end,positions,people),
            transition_tick=(removal or {}).get('tick',(convoy_receipt or {}).get('end_tick')),
            sequence=(removal or convoy_receipt or {}).get('sequence'),battle_id=(removal or {}).get('battle_id'),
            successor_marches=[s['id'] for s in follow],final_bag=current['bag'] if current else None,
            final_location=current['city'] if current else None,final_work=current['work'] if current else None,
            initial_meal_losses=sum(r['losses'] for r in m),final_journey_losses=demand['latest_journey_losses'],
            birth_sequence=birth['sequence'],birth_source=birth['source'],birth_destination=birth.get('target'),
            birth_people=people))
        details=dict(summary=rows[-1],birth=birth,issue=issue,first_and_latest_review=[review[0],review[-1]] if review else [],
            objective=None if current is None else current,terminal_convoy=convoy_receipt,original_march_trail=trail,
            battle=None if before_battle is None else {k:v for k,v in before_battle.items() if k!='people'},
            original_people_at_battle_end=relevant_people,successor_responsibilities=follow,
            actual_meals=[dict(tick=r['tick'],required=r['required_grain'],paid=r['paid_grain'],
                missing=r['missing_grain'],loss=r['losses'],status=r['unit_status'],city=r['current_city'])
                for r in m],book_unavailable=relevant_skips)
        yield rows[-1],details,review,recorded['open_responsibilities'],planner
    if not rows:
        yield None,None,[],recorded['open_responsibilities'],planner


def report(root,output,original_csv=None,reference=None):
    original=defaultdict(dict)
    if original_csv:
        with original_csv.open(encoding='utf-8',newline='') as stream:
            for row in csv.DictReader(stream):
                original[row['run']][row['episode']]=row
    rows,details,reviews,duties=[],[],[],[]
    planners={}
    comparability={}
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or not (folder/'execution.json').is_file() or folder.name.startswith('B0'):
            continue
        if original:
            run=read_json(folder/'execution.json')
            check(run['historical_prefix_verified']==72,folder)
            original_folder=reference/folder.name
            check(sha(folder/'command-hashes.json')==sha(original_folder/'command-hashes.json'),folder)
            count=exact_stream(original_folder/'events.jsonl.gz',folder/'events.jsonl.gz')
            comparability[folder.name]=dict(commands=72,**count)
        seen=set()
        for row,detail,checked,open_duties,planner in lifecycle(folder,original.get(folder.name) if original else None):
            planners[folder.name]=dict(planner)
            if row is not None:
                rows.append(row)
                details.append(detail)
                seen.add(row['episode'])
                reviews.extend(dict(run=folder.name,**line) for line in checked)
        duties.extend(dict(run=folder.name,**duty) for duty in open_duties)
        if original:
            check(seen==set(original[folder.name]),(folder,seen))
    if original:
        check(len(comparability)==5 and len(rows)==19,(len(comparability),len(rows)))
        check(sum(r['prior_target_status']=='left_queue_outcome_unconfirmed' for r in rows)==14,rows)
        check(sum(r['evidence']=='committed_terminal_state' for r in rows)==4,rows)
        check(sum(r['road_received'] for r in rows)==0,rows)
        total=Counter()
        for values in planners.values():
            total.update(values)
        check(all(total[k]==v for k,v in dict(opportunities=1571,searches=279,candidates=0,viable=0,no_corridor=1414,
            receiver_funded=122,donor_policy=15,no_spare_officer=6,active_or_exhausted=14).items()),total)
    output.mkdir(parents=True,exist_ok=True)
    csv_file(output/'demand-endpoints.csv',rows,headers=('run','episode'))
    csv_file(output/'road-duty-endpoints.csv',duties,headers=('run','mission'))
    save(output/'demand-lifecycle.json',details)
    with (output/'actual-candidate-reviews.jsonl').open('w',encoding='utf-8') as stream:
        for row in reviews:
            stream.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
    save(output/'scans-and-equivalence.json',dict(planners=planners,original_stream=comparability,
        derived_schema=SCHEMA,demand_count=len(rows),sum_first_need=sum(r['first_need'] for r in rows),
        status=dict(Counter(r['status'] for r in rows)),evidence=dict(Counter(r['evidence'] for r in rows))))
    return rows


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--original',type=Path)
    parser.add_argument('--reference',type=Path)
    args=parser.parse_args()
    report(args.root,args.output,args.original,args.reference)


if __name__=='__main__':
    main()
