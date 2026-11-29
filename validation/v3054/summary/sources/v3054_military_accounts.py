"""Accumulate ordered requests at their live deadline and trace the real field responsibility."""

from collections import Counter, defaultdict
from fractions import Fraction

from v305_verify import check, csv_file
from v3051_verify import save

FAILURES = {'wei': {'9:6'}, 'liu_zhang': {'190:3','219:2'}, 'zhang_lu': {'180:2'}}
FOCUSED = {'9:6','190:3','219:2','180:2','46:1','199:1','225:1','180:1','188:1','200:5','200:6','192:1','201:1','208:1'}
ATTRIBUTES = ('requested','credited','current_timely','original_timely','extra_current','original_only',
              'current_late','original_late','cancelled','unresolved')


def episode_trace(run, ids):
    return {(row['owner'],row['unit'],row['leg']):row for row in ids
            if row['layer']==run['label'] and row['kind']=='journey'}


def end_breakdown(request):
    rest=request['remaining']
    canceled=rest if request['status']=='cancelled_no_longer_needed' else 0
    request.update(cancelled=canceled,unresolved=rest-canceled,
                   current_late=request['credited']-request['current_timely'],
                   original_late=request['credited']-request['original_timely'])
    for basis in ('current','original'):
        check(request['requested']==sum(request[key] for key in
            (basis+'_timely',basis+'_late','cancelled','unresolved')),request)
    check(request['extra_current']-request['original_only']==request['current_timely']-request['original_timely'],request)


def fold_military(run, ids):
    journeys=episode_trace(run,ids)
    requests={}
    ordered=[]
    active={}
    meals_by_tick={}
    timeline=defaultdict(list)
    warehouses=defaultdict(list)
    for posting in run['refill_postings']:
        key=posting['commit'],posting['city'],posting['event_tick'],posting['balance_before'],posting['balance_after']
        warehouses[key].append(posting)
    for row in run['traces']:
        kind=row['kind']
        if kind=='unit_meal_settled' and row['unit_kind']=='march':
            key=row['owner'],row['unit_id'],row['tick']
            check(key not in meals_by_tick,key)
            meals_by_tick[key]=row
        elif kind=='road_march_transition' and row['action'] in ('departed','battle_return_departed','return_successor'):
            active[row['owner'],row['unit_id']]=row['journey_index']
        elif kind.startswith(('military_request_', 'military_receipt')):
            ep,owner,arm,t=(row[name] for name in ('episode','owner','army','tick'))
            if kind=='military_request_opened':
                check(ep not in requests and row['required']>0 and row['deadline']>=t,row)
                key=owner,arm,active.get((owner,arm))
                entry=journeys.get(key)
                month=(run['opening']['month']-1+(max(0,t-1)//30))%12+1
                requests[ep]=dict(episode=ep, owner=owner, army=arm, opened=t, open_sequence=row['sequence'],
                    open_commit=row['commit'], month=month, winter=month in (11,12,1,2,3),
                    requested=0,initial_amount=row['required'],original_deadline=row['deadline'],
                    deadline=row['deadline'],remaining=0,credited=0,current_timely=0,original_timely=0,
                    extra_current=0,original_only=0,status=None, journey=key[2],
                    identity=entry['identity'] if entry else None,
                    birth_sequence=entry['birth']['sequence'] if entry and entry['birth'] else None)
            item=requests[ep]
            check(item['owner']==owner and item['army']==arm and item['status'] is None,row)
            amount=item['remaining']
            deadline=item['deadline']
            credit=0
            timely=timely_original=None
            if kind=='military_request_opened':
                item['remaining']=item['requested']=row['required']
            elif kind=='military_request_updated':
                check(row['additional']==(max(0,row['required']-amount) if row['required'] is not None else 0),row)
                item['requested']+=row['additional']
                item['remaining']+=row['additional']
                item['deadline']=row['deadline']
            elif kind=='military_receipt':
                check(row['actual']>=0,row)
                credit=min(amount,row['actual'])
                check(row['credited']==credit,row)
                timely=t<=deadline
                timely_original=t<=item['original_deadline']
                item['credited']+=credit
                item['remaining']-=credit
                item['current_timely']+=credit*timely
                item['original_timely']+=credit*timely_original
                item['extra_current']+=credit*(timely and not timely_original)
                item['original_only']+=credit*(timely_original and not timely)
            elif kind=='military_request_closed':
                check(row['unmet']==amount,row)
                item.update(status=row['status'], closed=t, close_commit=row['commit'], close_sequence=row['sequence'])
                end_breakdown(item)
            data=dict(row, before=amount, after=item['remaining'], deadline_before=deadline, deadline_after=item['deadline'],
                      original_deadline=item['original_deadline'], current_timely=timely, original_timely=timely_original)
            ordered.append(data)
        if kind=='army_demand_observed':
            timeline[row['owner'],row['army']].append(row)
        elif kind=='road_march_transition':
            timeline[row['owner'],row['unit_id']].append(row)
        elif kind in ('road_opportunity','road_assessment','road_donor_filter'):
            parts=row['episode'].split(':')
            if len(parts)==3 and parts[1]=='march' and parts[2].isdigit():
                timeline[parts[0],int(parts[2])].append(row)
        elif kind=='unit_meal_settled' and row['unit_kind']=='march':
            timeline[row['owner'],row['unit_id']].append(row)
    for row in ordered:
        if row['kind']!='military_receipt':
            continue
        item=requests[row['episode']]
        if row['channel']=='city':
            meal=meals_by_tick[row['owner'],row['army'],row['tick']]
            refill=meal['refill']
            check(refill and meal['current_city']==row['source'] and
                  refill['actual_received_grain']==row['actual'] and
                  refill['warehouse_before']-refill['warehouse_after']==row['actual'],(row,meal))
            location=(row['commit'],row['source'],row['tick'],refill['warehouse_before'],refill['warehouse_after'])
            matches=warehouses[location]
            check(len(matches)==1,('actual refill must have one corresponding city debit',row,matches))
            row.update(real_meal_sequence=meal['sequence'],real_warehouse_sequence=matches[0]['sequence'])
            item.setdefault('receipt_links',[]).append((row['sequence'],meal['sequence'],matches[0]['sequence']))
    summed = Counter()
    for r in requests.values():
        check(r['status'] is not None,r)
        if r['winter']:
            summed.update(count=1,**{k:r[k] for k in ATTRIBUTES})
    return requests, ordered, timeline, dict(summed)


def join_requests(old, new):
    references=[]
    for runs in (old,new):
        ref=defaultdict(list)
        for row in runs.values():
            if row['identity'] and row['winter']:
                ref[row['identity'],row['opened']].append(row)
        references.append(ref)
    a,b=references
    pair_rows=[]
    present_old,present_new=set(),set()
    for identity in sorted(a.keys() & b.keys()):
        if len(a[identity])==len(b[identity])==1:
            ante,later=a[identity][0],b[identity][0]
            present_old.add(ante['episode'])
            present_new.add(later['episode'])
            pair_rows.append(('same_observed_journey_and_open_tick',ante,later))
    pair_rows.extend(('prior_only_exposure',r,None) for r in old.values() if r['winter'] and r['episode'] not in present_old)
    pair_rows.extend(('later_only_exposure',None,r) for r in new.values() if r['winter'] and r['episode'] not in present_new)
    table=[]
    totals=defaultdict(Counter)
    for class_name,a,b in pair_rows:
        output=dict(classification=class_name,prior_episode=a['episode'] if a else None,
                    later_episode=b['episode'] if b else None,prior_owner=a['owner'] if a else None,
                    later_owner=b['owner'] if b else None,prior_tick=a['opened'] if a else None,
                    later_tick=b['opened'] if b else None,
                    reason=('common' if a and b else 'no_same_departure_and_open_in_counterpart')
                    if (a or b)['identity'] else 'departure_identity_not_recorded')
        totals[class_name].update(prior_requests=int(a is not None),later_requests=int(b is not None))
        for metric in ATTRIBUTES:
            prev=a[metric] if a else 0
            now=b[metric] if b else 0
            counts={f'{metric}_prior':prev, f'{metric}_later':now, f'{metric}_delta':now-prev}
            output.update(counts)
            totals[class_name].update(counts)
        table.append(output)
    return table, totals


def write_ledger(legacy, current, full, ids, output):
    runs=legacy,current,full
    bundles=[fold_military(r,ids) for r in runs]
    for run, (_, _, _, measures) in zip(runs,bundles,strict=True):
        expected={
            'V3052':(105,65923,63138,58117,2008,7029,696,81),
            'V3053-B1':(136,97972,86150,85774,10664,11040,696,462),
            'V3053-B2':(136,97972,86150,85774,10664,11040,696,462),
        }[run['label']]
        check(tuple(measures[k] for k in ('count','requested','current_timely','original_timely','current_late',
                      'original_late','cancelled','unresolved'))==expected,measures)
    requests_all=[]
    traces=[]
    events_all=[]
    owner_rows=[]
    for run,(requests, ordered, timeline, sums) in zip(runs,bundles,strict=True):
        label=run['label']
        by_owner=defaultdict(Counter)
        for request in requests.values():
            if request['winter']:
                by_owner[request['owner']].update(count=1,**{v:request[v] for v in ATTRIBUTES})
            if request['episode'] in FOCUSED and request['winter']:
                key=(request['owner'],request['army'])
                episodes=[r for r in ordered if r['episode']==request['episode']]
                travel=timeline[key]
                ongoing=[r for r in travel if r['kind']=='unit_meal_settled' and request['opened']<=r['tick']<=request['closed']]
                traces.append(dict(layer=label, request=request,
                    request_events=episodes, related_journey_events=travel, meal_days_during_request=len(ongoing),
                    food_missing_during_request=sum(r['missing_grain'] for r in ongoing),
                    hunger_losses_during_request=sum(r['losses'] for r in ongoing),
                    last_known_city_before_deadline=next((r['current_city'] for r in reversed(travel)
                        if r['kind']=='unit_meal_settled' and r['current_city'] and r['tick']<=request['deadline']),None),
                    existing_logged_commitments=[r for r in run['army_convoy']
                        if (r['owner'],r['army'])==key],
                    ordinary_provider_candidates='not_recorded'))
        requests_all.extend(dict(layer=label,run=run['id'],**r) for r in requests.values())
        events_all.extend(dict(layer=label,run=run['id'],**r) for r in ordered)
        owner_rows.extend(dict(layer=label,owner=k,**v) for k,v in sorted(by_owner.items()))
    joined, contributions=join_requests(bundles[0][0],bundles[1][0])
    for metric in ATTRIBUTES:
        check(sum(row[metric+'_delta'] for row in joined)==bundles[1][3][metric]-bundles[0][3][metric],metric)
    raw_sums={run['label']:stats for run,(_,_,_,stats) in zip(runs,bundles,strict=True)}
    left,right=bundles[0][3],bundles[1][3]
    def rate(table,key):
        return Fraction(table[key]*100,table['requested'])
    diff={key:rate(right,key)-rate(left,key) for key in ('current_timely','original_timely','extra_current','original_only')}
    check(diff['current_timely']==diff['original_timely']+diff['extra_current']-diff['original_only'],diff)
    for a,b in zip(bundles[1][1],bundles[2][1],strict=True):
        check({k:v for k,v in a.items() if k not in ('sequence','real_meal_sequence','real_warehouse_sequence')}==
              {k:v for k,v in b.items() if k not in ('sequence','real_meal_sequence','real_warehouse_sequence')},
              ('B1/B2 economic receipts differ',a,b))
    csv_file(output/'military-requests-all.csv',requests_all)
    csv_file(output/'military-request-events-in-order.csv',events_all)
    csv_file(output/'military-winter-paired-exposures.csv',joined)
    csv_file(output/'military-winter-faction-decomposition.csv',owner_rows)
    save(output/'military-focused-responsibilities.json',traces)
    summary=dict(winter=raw_sums, due_growth=right['requested']-left['requested'],
        percentage_point_differences={k:float(v) for k,v in diff.items()},
        contribution_by_pair_class=contributions, B1_B2_semantic_request_events_equal=True,
        unmatched_opportunity='Observed real orders and receipts only; unavailable bids are not inferred as zero.')
    save(output/'military-summary.json',summary)
    return summary
