"""Independent checks specific to the two reuse receipts and scoped matrix."""
from argparse import ArgumentParser
from csv import DictReader
from pathlib import Path
from collections import defaultdict
import json

from v305_verify import check, csv_file, events, read_json, read_save


def receipt_posts(raw, output):
    result=[]
    for directory in sorted(raw.glob('*-tail-*')):
        if not directory.is_dir() or not (directory/'completed.json').exists():
            continue
        for meta in read_json(directory/'completed.json'):
            path=directory/meta['case']['id']
            data=read_json(path/'reuse.json')
            convoy=data['new_convoy']
            if not (path/'events.jsonl.gz').exists():
                continue
            state,_,_=read_save(path/'terminal.save.json.gz')
            rows=list(events(path/'events.jsonl.gz'))
            departure=next(r for r in rows if r['kind']=='convoy_departure' and r['id']==convoy)
            costs=[r for r in rows if r['kind']=='warehouse_posting' and r.get('convoy_id')==convoy
                   and r['city']==departure['source'] and r['category']=='convoy_load' and r['resource']=='grain']
            charged=-sum(r['delta'] for r in costs)
            check(charged==departure['cargo']['grain']+departure['rations'],departure)
            check(all(r['commit']==departure['commit'] for r in costs),costs)
            commit=next(r for r in rows if r['kind']=='committed_command' and r['commit']==departure['commit'])
            occupied=[row for row in commit['convoys']+commit['marches'] if data['officer'] in row['officers']]
            check(len(occupied)==1 and occupied[0]['id']==convoy,occupied)
            meal=[r for r in rows if r['kind']=='unit_meal_settled' and r['unit_kind']=='convoy'
                  and r['unit_id']==convoy and r['owner']==departure['owner']]
            check(meal and any(r['paid_grain']>0 for r in meal),departure)
            final=next(r for r in state['extension']['logistics']['convoys'] if r['id']==convoy)
            check(final['officers']==[data['officer']],final)
            result.append(dict(run=directory.name,case=path.name,escort=data['officer'],convoy=convoy,
                source=departure['source'],destination=departure['target'],turn=departure['turn'],
                paid_grain=charged,paid_cargo=departure['cargo']['grain'],paid_bag=departure['rations'],
                commit=departure['commit'],meal_days=len(meal),actual_meals=sum(r['paid_grain'] for r in meal),
                open_return=final['status'],open_bag=final['journeys'][-1]['supply']['remaining']))
    csv_file(output,result)
    return result


def command_scope(archive, root):
    data=read_json(root/'matrix/completed.json')
    old=archive/'raw/matrix'
    check(len(data)==10 and all(r['completed_turns']==72 for r in data), 'Candidate matrix did not complete')
    new_ids={(r['case']['scenario'],r['case']['seed'],r['case']['strategy']) for r in data}
    check(len(new_ids)==5,new_ids)
    matched=[]
    for meta in data:
        case=meta['case']
        ago=read_json(old/case['id']/'identity.json')
        left,_,catalog=read_save(old/case['id']/'opening.save.json.gz')
        right,_,other_catalog=read_save(root/'matrix'/case['id']/'opening.save.json.gz')
        exp=right['extension']
        check(catalog==other_catalog and left['rng']==right['rng'],case)
        check(left['extension']['route_safety_rules_version']==305 and exp['route_safety_rules_version']==3051,case)
        copy=exp.pop('route_safety_rules_version')
        old_v=left['extension'].pop('route_safety_rules_version')
        check(copy==3051 and old_v==305 and left==right,('Initial state changed outside rule version',case))
        matched.append(dict(id=case['id'],catalog=catalog,rng=left['rng'],sha=meta['source']['source'],
                            reference=ago['source']['source'],new=meta['sha256'],reference_files=ago['sha256']))
    return matched


def numbers(data, output):
    def read(path):
        with path.open(newline='',encoding='utf-8') as src:
            return list(DictReader(src))
    old=data/'reference'
    rows=read(old/'scenario-scores.csv')
    current=read(data/'scenario-scores.csv')
    index={(row['id'],tag):row for tag,table in (('old',rows),('new',current)) for row in table}
    fields=('city_food_missing','shortage_city_turns','march_food_missing','march_hunger_days',
            'march_hunger_losses','convoy_hunger_losses','unresolved_grain','small_faction_survival_rate',
            'requested_grain','road_orders','road_handoffs','road_open','city_food_required','city_food_paid',
            'march_food_required','march_food_paid','ai_sorties','battles','final_active_troops','final_population')
    comparison=[]
    summary=defaultdict(dict)
    for new in current:
        label=new['id']
        kind=new['group']
        raw=label[3:]
        stable=index[f'B0-{raw}','old']
        prior=index[label,'old']
        for field in fields:
            first,older,after=(float(row[field]) if row.get(field) else None for row in (stable,prior,new))
            if field in ('city_food_missing','march_food_missing','march_hunger_losses','convoy_hunger_losses',
                         'road_orders','road_handoffs','battles','unresolved_grain','ai_sorties'):
                volume=summary[kind].setdefault(field,{'stable':0,'previous':0,'new':0})
                for position,value in zip(volume,(first,older,after)):
                    volume[position]+=int(value or 0)
            if first is None or older is None or after is None:
                judged='unavailable'
            else:
                prefer_greater=field=='small_faction_survival_rate'
                direction=1 if prefer_greater else -1
                judged=('stable_or_better' if (after-first)*direction>=0 else
                        'improved_still_below_stable' if (after-older)*direction>0 else 'below_stable')
            if field not in ('city_food_missing','shortage_city_turns','march_food_missing','march_hunger_days',
                      'march_hunger_losses','convoy_hunger_losses','unresolved_grain','small_faction_survival_rate'):
                judged='reported'
            comparison.append(dict(case=raw,arm=kind,metric=field,stable=first,previous=older,new=after,
                delta_previous=None if after is None or older is None else after-older,
                delta_stable=None if after is None or first is None else after-first,result=judged))
    csv_file(output/'targeted-recovery.csv',comparison)
    (output/'aggregates.json').write_text(json.dumps(summary,indent=2)+'\n')


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('evidence',type=Path)
    parser.add_argument('reference',type=Path)
    parser.add_argument('summary',type=Path)
    args=parser.parse_args()
    args.summary.mkdir(parents=True,exist_ok=True)
    receipt_posts(args.evidence,args.summary/'escort-reuse-postings.csv')
    proof=command_scope(args.reference,args.evidence)
    (args.summary/'matrix-opening-equivalence.json').write_text(json.dumps(proof,indent=2)+'\n')
    numbers(args.summary/'matrix',args.summary)


if __name__=='__main__':
    main()
