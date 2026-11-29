"""Reconcile the two Chibi AI211 late economic obligations from immutable event streams."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from v3051_verify import save
from v305_verify import Warehouse, actual_consumption, check, check_files, city_accounts, events, read_json, read_save, sha

from v3054_city_accounts import OPENING, fold_targets
from v3054_military_accounts import write_ledger

CASE='208-10-2026-211'
BASE = '9b8237bd9d4a892cb4368712c7c99911362e59a7'
LAST = '10a2d0cf31a813551c3a747d8026a63f4f07cac8'


def load(folder, label, expected):
    identity=read_json(folder/'identity.json')
    check_files(folder,identity['sha256'])
    check(identity['source']['source']==expected and identity['completed_turns']==72,(folder,expected))
    opening, opening_digest, catalog=read_save(folder/'opening.save.json.gz',identity['case'])
    end, ending_digest, final_catalog=read_save(folder/'terminal.save.json.gz',identity['case'])
    check(catalog==final_catalog and opening['seed']==2026 and end['rng']==identity['rng'],folder)
    warehouse=Warehouse(opening)
    traces=[]
    city_meals=[]
    target_postings=[]
    refill_postings=[]
    dispatch=[]
    count=Counter()
    path=folder/'events.jsonl.gz'
    selection={'road_march_transition','road_battle_route_settled','unit_meal_settled','road_opportunity',
               'road_assessment','road_donor_filter','army_demand_observed','convoy_departure','convoy_delivery',
               'convoy_reroute','convoy_terminal','road_order','road_handoff','road_request'}
    for sequence,row in enumerate(events(path),1):
        check(row['sequence']==sequence,(folder,sequence))
        warehouse.record(row,1)
        kind=row['kind']
        count[kind]+=1
        if kind=='warehouse_posting':
            if row['city'] in OPENING:
                target_postings.append(row)
            if row['resource']=='grain' and row['category']=='march_supply.advance_unit':
                refill_postings.append(row)
        elif kind=='city_meal_settled':
            city_meals.append(row)
        elif kind=='army_convoy':
            dispatch.append(row)
        if kind in selection or kind.startswith(('military_request_','military_receipt')):
            traces.append(row)
    check(warehouse.accounts==city_accounts(end) and warehouse.commands==72,folder)
    totals=actual_consumption(path,warehouse)
    proof=dict(engine=expected,catalogue=catalog,raw_sha256=sha(path),opening_save_sha256=sha(folder/'opening.save.json.gz'),
               terminal_save_sha256=sha(folder/'terminal.save.json.gz'),command_file_sha256=sha(folder/'command-hashes.json'),
               opening_state=opening_digest,terminal_state=ending_digest,actual_event_counts=count,actual_meals=totals)
    return dict(label=label,id=folder.name,proof=proof, opening=opening, traces=traces,
                city_meals=city_meals,target_postings=target_postings,refill_postings=refill_postings, army_convoy=dispatch)


def main():
    parser=ArgumentParser(description=__doc__)
    for arg in ('historical','fresh','journeys','output'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    old=load(args.historical/'matrix'/('B1-'+CASE),'V3052',BASE)
    new=load(args.fresh/'matrix'/('B1-'+CASE),'V3053-B1',LAST)
    full=load(args.fresh/'matrix'/('B2-'+CASE),'V3053-B2',LAST)
    for city in OPENING:
        check(old['opening']['cities'][city]==new['opening']['cities'][city],'opening city mismatch')
    args.output.mkdir(parents=True,exist_ok=True)
    ids=[row for layer in read_json(args.journeys/'identity-resolution.json').values() for row in layer['journeys']]
    for dataset in ('target_postings','city_meals'):
        for a,b in zip(new[dataset],full[dataset],strict=True):
            check({key:value for key,value in a.items() if key!='sequence'}==
                  {key:value for key,value in b.items() if key!='sequence'}, ('B1/B2 same city ledger',dataset,a,b))
    city=fold_targets(old,new,args.output)
    city['B1_B2_semantic_city_postings_equal']=True
    spotlight={121,195,240,241,242}
    save(args.output/'city-special-responsibilities.json',[
        row for row in new['traces']
        if (row['kind'].startswith('convoy_') and row.get('id')==42)
        or (row['kind']=='road_march_transition' and row['unit_id'] in spotlight)
        or (row['kind']=='unit_meal_settled' and row['unit_id'] in spotlight
            and row['refill'] and row['current_city'] in OPENING)])
    military=write_ledger(old,new,full,ids,args.output)
    save(args.output/'data-provenance.json',dict(city_breakdown=city,
         input_runs={v['label']:v['proof'] for v in (old,new,full)},
         army_unresolved={key:val['unresolved'] for key,val in military['winter'].items()},
         full_game_rules='historical V3052 and V3053; analysis executes no commands'))


if __name__=='__main__':
    main()
