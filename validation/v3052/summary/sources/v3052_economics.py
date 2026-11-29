"""Recompute four-layer economic comparisons and the two Red Cliffs trails."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
import csv

from v305_verify import check, csv_file, events, percent, read_json, sha, verify_run
from v3051_verify import save

NEGATIVE=('shortage_city_turns','city_food_missing','march_food_missing','march_hunger_days',
          'march_hunger_losses','convoy_hunger_losses','unresolved_grain')
TIMELY=('timely_grain_rate','original_deadline_grain_rate','timely_order_rate')
SMALL='small_faction_survival_rate'
FOCUS_CITIES={
    211:('badong','shujun','xinggu','yiling','yidu','nanjun','wuling','jiujiang'),
    212:('guangling','xiapi','henan','tianshui','jiangxia','changsha','danyang'),
}


def capture(input_dir,output,layer):
    rows=[]
    for folder in sorted(input_dir.glob('B?-*')):
        if not (folder/'identity.json').is_file():
            continue
        meta=read_json(folder/'identity.json')
        score,_=verify_run(input_dir,meta)
        rows.append(dict(layer=layer,**score))
    check(rows,(input_dir,layer))
    save(output,rows)
    return rows


def pares(old,new):
    excluded={'id','strategy','scenario','seed','group','initial_versions','layer','input','fixture_id','input_sha256',
          'max_days','completed_turns','road_rules','mean_turn_cpu','p95_turn_cpu','peak_mib','flush_wall',
          'files_verified','raw_sequences','final_checksum','outcome','start','turns','focus','raw_window_stop'}
    metrics=sorted(key for key in old.keys()|new.keys() if key not in excluded and all(
        value is None or type(value) in (int,float) for value in (old.get(key),new.get(key))))
    for field in metrics:
        a,b=old.get(field),new.get(field)
        complete=old['completed_turns']==new['completed_turns']==72
        delta=b-a if a is not None and b is not None and complete else None
        relative=percent(delta,a) if delta is not None else None
        threshold=None
        flag=False
        if delta is not None:
            if field in NEGATIVE:
                threshold='strict relative increase >20%, or zero to positive'
                flag=(a==0 and b>0) or bool(a and 5*(b-a)>a)
            elif field in TIMELY:
                threshold='strict drop >5 percentage points'
                flag=delta<-5
            elif field==SMALL:
                threshold='strict drop >10 percentage points'
                flag=delta<-10
        yield dict(scenario=old['scenario'],seed=old['seed'],strategy=old['strategy'],
                   old=f"{old['layer']} {old['group']}",new=f"{new['layer']} {new['group']}",metric=field,
                   before=a,after=b,delta=delta,relative_percent=relative,paired=complete,
                   exact_recovery=b is not None and b==a and complete,threshold=threshold,alert=flag)


def comparisons(scores):
    source={(r['scenario'],r['seed'],r['strategy'],r['layer'],r['group']):r for r in scores}
    all_rows,reference=[],[]
    for scenario,seed,ai in sorted({k[:3] for k in source}):
        def score(layer,arm):
            return source[scenario,seed,ai,layer,arm]
        base=score('B0','B0')
        for arm in ('B1','B2'):
            c=score('V3052',arm)
            history=(base,score('V305',arm),score('V3051',arm),c)
            for a in history[:-1]:
                all_rows.extend(pares(a,c))
            for field in NEGATIVE+TIMELY+(SMALL,'city_food_required','city_food_paid','march_food_required',
                       'march_food_paid','final_population','final_active_troops','final_grain','final_gold','ai_sorties',
                       'battles','convoy_departures','road_orders','road_handoffs','road_receipt_grain'):
                v=[row.get(field) for row in history]
                reference.append(dict(scenario=scenario,seed=seed,strategy=ai,group=arm,metric=field,
                    B0=v[0],V305=v[1],V3051=v[2],V3052=v[3],
                    delta_vs_V3051=v[3]-v[2] if v[3] is not None and v[2] is not None else None))
        all_rows.extend(pares(score('V3052','B1'),score('V3052','B2')))
    return all_rows,reference


def city_and_unit_trails(root,new,output):
    city_meals=[]
    postings=[]
    army_exposures=[]
    original_meals={}
    route_activities=[]
    receipts=[]
    for strategy,cities in FOCUS_CITIES.items():
        case='208-10-2026-'+str(strategy)
        samples=(('B0',root/'v305'/'raw/matrix'/('B0-'+case)),
                 ('V305',root/'v305'/'raw/matrix'/('B1-'+case)),
                 ('V3051',root/'v3051'/'raw/matrix'/('B1-'+case)),
                 ('V3052',new/('B1-'+case)))
        for label,folder in samples:
            armies=defaultdict(Counter)
            for e in events(folder/'events.jsonl.gz'):
                role=e['kind']
                if role=='city_meal_settled' and e['city'] in cities:
                    check(e['required_grain']==e['paid_grain']+e['missing_grain'] and
                          e['required_grain']==e['resident_due']+e['garrison_due'],e)
                    city_meals.append(dict(layer=label,strategy=strategy,**e))
                    if label in ('V305','V3051'):
                        original_meals[label,strategy,e['city'],e['settlement_tick']]=e
                elif role=='warehouse_posting' and e['city'] in cities and e['commit']>= (46 if strategy==211 else 7):
                    postings.append(dict(layer=label,strategy=strategy,**e))
                elif role=='unit_meal_settled':
                    k=e['owner'],e['unit_kind'],e['unit_id']
                    stats=armies[k]
                    stats.update(days=1,due=e['required_grain'],paid=e['paid_grain'],missing=e['missing_grain'],
                        hunger_days=e['hunger_day'],losses=e['losses'],
                        waiting_days=e['unit_status']=='waiting',returning_days=e['unit_status']=='returning')
                    stats['first_tick']=stats.get('first_tick',e['tick'])
                    stats['last_tick']=e['tick']
                    stats['initial_route']=stats.get('initial_route',e['route'])
                    stats['last_route']=e['route']
                    stats['refill_grain']+=(e.get('refill') or {}).get('actual_received_grain',0)
                elif role in ('convoy_terminal','convoy_departure','road_safety_decision') and (
                        e.get('id',e.get('unit_id'))==2 if strategy==212 else
                        e.get('id',e.get('unit_id'))==34 and e.get('owner')=='liu_zhang'):
                    receipts.append(dict(layer=label,strategy=strategy,**e))
                elif role in ('ai_sortie','battle_settled','convoy_departure','convoy_delivery','convoy_reroute',
                              'military_request_opened','military_receipt','military_request_closed'):
                    recorded_time=e.get('commit') or e.get('turn') or e.get('event_turn')
                    if recorded_time is not None and recorded_time >= (46 if strategy==211 else 7):
                        route_activities.append(dict(layer=label,strategy=strategy,**e))
            for (owner,kind,ident),stats in sorted(armies.items()):
                army_exposures.append(dict(layer=label,strategy=strategy,owner=owner,unit_kind=kind,unit_id=ident,**stats))
    positions=(('nanjun',650,9),('wuling',670,350),('wuling',680,316),('jiujiang',680,969),
               ('wuling',700,283),('wuling',710,162),('xinggu',400,593))
    differences=[]
    for city,tick,gap in positions:
        a,b=(original_meals[k,211,city,tick] for k in ('V305','V3051'))
        check(b['missing_grain']==gap and a['missing_grain']==(gap if city=='xinggu' else 0),(a,b))
        fields=('owner','resident_due','garrison_due','population','active_garrison','reserve_troops',
                'required_grain','paid_grain','grain_before_settlement','grain_after_settlement','missing_grain','sequence')
        differences.append(dict(city=city,tick=tick,classification='preexisting' if city=='xinggu' else 'new_v3051',
            **{f'{prefix}_{field}':row[field] for prefix,row in (('v305',a),('v3051',b)) for field in fields}))
    check(sum(x['v3051_missing_grain'] for x in differences if x['classification']=='new_v3051')==2089,differences)
    csv_file(output/'red-cliffs-211-six-new-deficits.csv',differences)
    csv_file(output/'red-cliffs-city-meals.csv',city_meals)
    csv_file(output/'red-cliffs-ordered-city-postings.csv',postings)
    csv_file(output/'red-cliffs-actual-unit-meals-by-leg-responsibility.csv',army_exposures)
    # Preserve battle results (including details), routes, and successes in raw
    # inputs. Export activity index for locating the signed raw rows.
    csv_file(output/'red-cliffs-post-divergence-activity.csv',[
        {k:v for k,v in row.items() if k not in ('record','legs','quote','profile')} for row in route_activities])
    save(output/'red-cliffs-triggered-convoy-evidence.json',receipts)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('history','matrix'))
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    reference=args.root/'references'
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    if args.phase=='history':
        for label in ('v305','v3051'):
            capture(reference/label/'raw/matrix',out/(label+'-score.json'),label.upper())
    else:
        v305=read_json(out/'v305-score.json')
        v3051=read_json(out/'v3051-score.json')
        b0=[dict(r,layer='B0') for r in v305 if r['group']=='B0']
        latest=capture(args.root/'matrix',out/'v3052-score.json','V3052')
        check(len(b0)==5 and len(v305)==15 and len(v3051)==10 and len(latest)==10,
              (len(b0),len(v305),len(v3051),len(latest)))
        rows=b0+[r for r in v305 if r['group']!='B0']+v3051+latest
        csv_file(out/'scenario-scores.csv',rows)
        pairs,recovery=comparisons(rows)
        csv_file(out/'pairwise.csv',pairs)
        csv_file(out/'four-layer-recovery.csv',recovery)
        csv_file(out/'balance-alerts.csv',[r for r in pairs if r['alert']])
        city_and_unit_trails(reference,args.root/'matrix',out)
        save(out/'comparison-status.json',dict(b0_reused=len(b0),new_runs=len(latest),pairs=len(pairs),
            alerts=dict(Counter(f"{r['old']} → {r['new']}" for r in pairs if r['alert'])),
            natural_road_handoffs=sum(r['road_handoffs'] for r in latest),
            full_comparability=all(r['paired'] for r in pairs)))


if __name__=='__main__':
    main()
