"""Reconcile the full ordered city ledgers and real obligation at each late Chibi meal."""

from collections import Counter, defaultdict
from pathlib import Path

from v305_verify import csv_file, check
from v3051_verify import save

TARGETS = (('danyang',620), ('jiujiang',640), ('jiujiang',650), ('jiujiang',670))
RESOURCES = ('grain','gold','ownership')
OPENING = {'danyang':'wu','jiujiang':'wei'}
SITE_TYPES = {
    'regular_income':'agriculture_and_regular_income', 'civil_bonus':'civil_income_bonus',
    'harvest_bonus':'harvest_bonus', 'market_exchange':'market',
    'convoy_load':'convoy_dispatch', 'convoy_receipt':'convoy_delivery_or_return',
    'travel._arrivals':'overland_bag_return', 'travel._queue_march':'march_departure',
    'march_supply.advance_unit':'march_refill',
    'battle_supply._new_side':'battle_provision', 'battle_supply.settle':'battle_provision_return',
    'battle_reinforcements._order':'battle_reinforcement_dispatch',
    'battle_reinforcements.advance_returns':'battle_reinforcement_return',
    'battle_reinforcements.withdraw':'battle_withdrawal_bag',
    'city_consumption':'city_meal_paid', 'payroll.pay_city':'payroll',
    'domestic.run_automatic':'domestic_automatic', 'domestic.finish_faction_turn':'domestic_turn_end',
}


def installment(value, part):
    return value*part//3-value*(part-1)//3


def food_components(row):
    """Separate military components by applying reserves after the active-only obligation."""
    part={11:1,21:2,1:3}[row['event_day']]
    active=row['active_garrison']
    reserves=row['reserve_troops']
    people=row['population']
    options=[]
    for rate in (3,4,5):
        civil=(people*rate*30+4999)//5000
        active_month=(active*30*30+4999)//5000
        full_month=((active*30+reserves*15)*30+4999)//5000
        civil_due=installment(civil,part)
        total=installment(civil+full_month,part)
        if (civil_due,total)==(row['resident_due'],row['required_grain']):
            active_only=installment(civil+active_month,part)-civil_due
            options.append((rate,active_only,total-civil_due-active_only))
    check(options,('city obligation has no valid active/reserve/civil accounting',row))
    split=sorted({(a,r) for _,a,r in options})
    return dict(compatible_resident_rates_percent=[r for r,_,_ in options],
                active_due=split[0][0] if len(split)==1 else None,
                reserve_marginal_due=split[0][1] if len(split)==1 else None,
                military_split_alternatives=split)


def city_view(run):
    meal_map={(r['city'],r['settlement_tick']):r for r in run['city_meals'] if r['city'] in OPENING}
    departures=defaultdict(list)
    refills=defaultdict(list)
    returns=defaultdict(list)
    battles=defaultdict(list)
    convoys=defaultdict(list)
    for row in run['traces']:
        kind=row['kind']
        if kind=='road_march_transition':
            label=row['action']
            if label=='departed':
                departures[row['commit'],row['journey_source'],row['owner'],row['bag']].append(row)
            if row['stored_grain']>0:
                returns[row['commit'],row['city'],row['owner'],row['stored_grain']].append(row)
        elif kind=='unit_meal_settled' and row['refill'] and row['current_city'] in OPENING:
            r=row['refill']
            refills[row['commit'],row['current_city'],row['tick'],r['warehouse_before'],r['warehouse_after']].append(row)
        elif kind=='road_battle_route_settled':
            for side in row['settlement']:
                if side['stored']>0:
                    battles[row['commit'],side['city'],side['stored']].append(row)
        elif kind.startswith('convoy_') and row.get('id') is not None:
            convoys[row['id']].append(row)
    rows=[]
    for row in run['target_postings']:
        kind=row['category']
        commit,city,owner,gain=(row[key] for key in ('commit','city','owner','delta'))
        related=[]
        if kind=='travel._queue_march' and row['resource']=='grain':
            related=departures[commit,city,owner,-gain]
        elif kind=='march_supply.advance_unit' and row['resource']=='grain':
            related=refills[commit,city,row.get('event_tick'),row['balance_before'],row['balance_after']]
        elif kind=='travel._arrivals' and row['resource']=='grain':
            related=returns[commit,city,owner,gain]
        elif kind=='battle_supply.settle' and row['resource']=='grain':
            related=battles[commit,city,gain]
        elif kind=='city_consumption':
            related=[meal_map[city,row['event_tick']]]
        elif kind in ('convoy_load','convoy_receipt') and row.get('convoy_id') is not None:
            related=[r for r in convoys[row['convoy_id']] if r['commit']==commit]
        status='not_recorded'
        if related:
            status='same_convoy_id' if row.get('convoy_id') is not None else (
                'unique_transaction_amount' if len(related)==1 else 'ambiguous_amount')
        rows.append(dict(row, layer=run['label'], run=run['id'], family=SITE_TYPES.get(kind,'other_posting'),
                         trace_status=status, linked_events=[
                             {k:r[k] for k in ('kind','sequence','tick','unit_id','battle_id','id','owner','action')
                              if k in r} for r in related]))
    return rows, meal_map


def delta(rows):
    return sum(r['delta'] for r in rows)


def cut(rows, meal, resource):
    selected=[r for r in rows if r['resource']==resource and r['sequence']<meal['sequence']]
    if resource=='grain':
        own=[r for r in selected if r['category']=='city_consumption' and r.get('event_tick')==meal['settlement_tick']]
        check(len(own)==int(meal['paid_grain']>0),('meal debit multiplicity',meal))
        if own:
            check(own[0]['balance_before']==meal['grain_before_settlement']
                  and own[0]['balance_after']==meal['grain_after_settlement'],meal)
            selected=[r for r in selected if r['sequence']<own[0]['sequence']]
    return selected


def prefixes(old,new):
    """Locate each account's first differing command and ordered posting."""
    groups = []
    for rows in (old,new):
        calls=defaultdict(list)
        for row in rows:
            calls[row['commit']].append(row)
        groups.append(calls)
    a,b=groups
    detail=None
    for commit in sorted(a.keys()|b.keys()):
        if detail is not None:
            break
        aa,bb=a[commit],b[commit]
        for n in range(max(len(aa),len(bb))):
            av=aa[n] if n<len(aa) else None
            bv=bb[n] if n<len(bb) else None
            fields=('owner','balance_before','balance_after','delta','category','event_turn')
            left,right=([r[f] for f in fields] if r else None for r in (av,bv))
            if left!=right:
                detail=dict(commit=commit,position=n+1,old=av,new=bv)
                break
    return detail


def fold_targets(old,new,output):
    runs=(old,new)
    views=[city_view(r) for r in runs]
    posting_output=[r for rows, _ in views for r in rows]
    meal_output=[]
    coverage=[]
    totals=[]
    chronological=[]
    first={}
    for city in OPENING:
        for resource in RESOURCES:
            accounts=[[r for r in rows if r['city']==city and r['resource']==resource] for rows,_ in views]
            first[city+':'+resource]=prefixes(*accounts)
    for city,tick in TARGETS:
        case_rows=[]
        for run,(posts,meals) in zip(runs,views,strict=True):
            opening=run['opening']['cities'][city]
            check(opening['owner']==OPENING[city],city)
            meal=dict(meals[city,tick],**food_components(meals[city,tick]))
            selections={resource:cut([p for p in posts if p['city']==city],meal,resource) for resource in RESOURCES}
            grain=opening['grain']+delta(selections['grain'])
            gold=opening['gold']+delta(selections['gold'])
            ownership=selections['ownership']
            owner=ownership[-1]['balance_after'] if ownership else opening['owner']
            check(grain==meal['grain_before_settlement'] and owner==meal['owner'],(run['id'],meal))
            gold_last=selections['gold'][-1]['balance_after'] if selections['gold'] else opening['gold']
            check(gold==gold_last,(run['id'],meal,'gold balance'))
            meal_output.append(dict(layer=run['label'],run=run['id'],**meal,grain_at_cut=grain,gold_at_cut=gold))
            case_rows.append(selections)
            coverage.append(dict(layer=run['label'],city=city,tick=tick,meal_sequence=meal['sequence'],
                open_grain=opening['grain'],grain=grain,net_grain=grain-opening['grain'],
                open_gold=opening['gold'],gold=gold,net_gold=gold-opening['gold'],owner=owner))
        a,b=case_rows
        for resource in ('grain','gold'):
            subtotals=[Counter(),Counter()]
            by_command=[Counter(),Counter()]
            for blocks,sub,steps in zip(case_rows,subtotals,by_command,strict=True):
                for row in blocks[resource]:
                    sub[row['category']]+=row['delta']
                    steps[row['commit']]+=row['delta']
            for cat in sorted(subtotals[0].keys() | subtotals[1].keys()):
                x,y=(r[cat] for r in subtotals)
                totals.append(dict(city=city,tick=tick,resource=resource,category=cat,prior=x,new=y,delta=y-x))
            imbalance=0
            for cmd in sorted(by_command[0].keys() | by_command[1].keys()):
                x,y=(r[cmd] for r in by_command)
                imbalance+=y-x
                chronological.append(dict(city=city,tick=tick,resource=resource,command=cmd,
                                           prior=x,new=y,delta=y-x,cumulative_delta=imbalance))
            check(imbalance==delta(b[resource])-delta(a[resource]),(city,tick,resource))
    save(output/'city-account-first-differences.json',first)
    csv_file(output/'city-full-ordered-warehouse.csv',posting_output)
    csv_file(output/'city-full-meals.csv',[dict(layer=r['label'],run=r['id'],**meal)
                                       for r in runs for meal in r['city_meals'] if meal['city'] in OPENING])
    csv_file(output/'city-account-checkpoints.csv',coverage)
    csv_file(output/'city-obligation-at-deficits.csv',meal_output)
    csv_file(output/'city-difference-by-posting.csv',totals)
    csv_file(output/'city-difference-by-command.csv',chronological)
    return dict(targets=len(TARGETS),full_posting_rows=len(posting_output),meal_obligations=coverage,
                links=dict(Counter(r['trace_status'] for r in posting_output)))
