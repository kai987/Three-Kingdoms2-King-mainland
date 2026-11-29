"""Check the revised V3052 endpoint reports without importing their generator."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import csv
import json

from v305_verify import check, events, read_json, read_save


def index(rows):
    result={(row['run'],row['episode']):row for row in rows}
    check(len(result)==len(rows),'Repeated demand identity')
    return result


def same_rows(old,new,changed):
    check(old.keys()==new.keys(),'Historical demand population changed')
    for key,base in old.items():
        row=new[key]
        for column,value in base.items():
            if column=='received_city' and key in changed:
                check((value,row[column])==changed[key],(key,column))
            else:
                check(row[column]==value,(key,column,value,row[column]))


def raw_row(folder,sequence):
    return next(row for row in events(folder/'events.jsonl.gz') if row.get('sequence')==sequence)


def verify(raw,old,corrected):
    examples={}
    for cohort in ('original','candidate'):
        old_dir=old/'summary/data'/f'lifecycle-{cohort}'
        new_dir=corrected/cohort
        before=index([entry['summary'] for entry in read_json(old_dir/'demand-lifecycle.json')])
        after=index([entry['summary'] for entry in read_json(new_dir/'demand-lifecycle.json')])
        with (old_dir/'demand-endpoints.csv').open(newline='',encoding='utf-8') as handle:
            before_csv=index(list(csv.DictReader(handle)))
        with (new_dir/'demand-endpoints.csv').open(newline='',encoding='utf-8') as handle:
            after_csv=index(list(csv.DictReader(handle)))
        lost_key=('B2-208-10-2026-212','wei:march:240')
        differences={lost_key:('wei',None)} if cohort=='candidate' else {}
        same_rows(before,after,differences)
        same_rows(before_csv,after_csv,{key:(a,'') for key,(a,_) in differences.items()})
        for name in ('road-duty-endpoints.csv','actual-candidate-reviews.jsonl'):
            check((old_dir/name).read_bytes()==(new_dir/name).read_bytes(),(cohort,name))
        nonderived_before=read_json(old_dir/'scans-and-equivalence.json')
        nonderived_after=read_json(new_dir/'scans-and-equivalence.json')
        nonderived_after.pop('derived_schema')
        check(nonderived_before==nonderived_after,(cohort,'scans'))
        check(len(after)==19 and all(row['attempts']==row['road_received']==0 for row in after.values()),cohort)
        examples[cohort]=dict(count=len(after),due=sum(row['due'] for row in after.values()),
            demand=sum(row['first_need'] for row in after.values()),
            terminal_status=dict(Counter(row['status'] for row in after.values())),
            receipt_evidence=dict(Counter(row['receipt_evidence'] for row in after.values())))
        if cohort=='original':
            reroute_key=('B2-208-10-2026-211','wei:march:225')
            r=after[reroute_key]
            check((r['received_city'],r['birth_destination'],r['origin_task_evidence'])==
                  ('danyang','runan','not_observed'),r)
            check(sum(row['origin_task_evidence']=='destination_reached' for row in after.values())==13,cohort)
            supplements=raw/'supplement'
            ordinary={
                ('B2-207-09-2034-211','liu_zhang:march:179'):4,
                ('B2-208-10-2026-212','ma_teng:march:187'):28,
            }
            for key,stored in ordinary.items():
                row=after[key]
                receipt=raw_row(supplements/key[0],row['sequence'])
                check(receipt['kind']=='road_march_transition' and receipt['action']=='city_received'
                      and receipt['city']==row['received_city'] and receipt['bag']==receipt['stored_grain']==stored,receipt)
            convoy=after['B2-207-09-2034-211','liu_zhang:convoy:29']
            delivery=raw_row(supplements/convoy['run'],64817)
            returned=raw_row(supplements/convoy['run'],79186)
            check((delivery['kind'],delivery['commit'],delivery['turn'],delivery['target'],
                   delivery['cargo']['grain'],delivery['cargo']['gold'])==('convoy_delivery',50,51,'nanyang',8510,538),delivery)
            check((returned['kind'],returned['city'],returned['end_tick'],returned['received_officers'])==
                  ('convoy_terminal','wenshan',600,[135]),returned)
            check(convoy['issued']==540 and convoy['original_delivery_receipts']==[delivery]
                  and convoy['received_city']=='wenshan' and convoy['origin_task_evidence']=='cargo_delivered',convoy)
            examples['delivery_before_return']=dict(delivery=delivery,reception=returned)
        else:
            row=after[lost_key]
            folder=raw/'matrix'/row['run']
            event=raw_row(folder,96959)
            flip=raw_row(folder,96953)
            check((flip['kind'],flip['category'],flip['city'],flip['balance_before'],flip['balance_after'],flip['commit'])==
                  ('warehouse_posting','ownership_transfer','wei','wei','ma_teng',72),flip)
            check((event['action'],event['city'],event['location'],event['tick'],event['commit'],event['bag'],
                   event['stored_grain'],event['discarded_grain'])==('origin_lost','wei','qiao',720,72,0,0,0),event)
            check((row['received_city'],row['event_city'],row['origin_city'],row['event_location'],row['receipt_evidence'])==
                  (None,'wei','wei','qiao','not_applicable'),row)
            end,checksum,_=read_save(folder/'terminal.save.json.gz')
            officer=end['officers']['685']
            roster=[(city,data['owner']) for city,data in end['cities'].items() if 685 in data['roster']['officer_ids']]
            check(roster==[('changshan','wei')] and end['battle'] is None and
                  all(685 not in unit['officers'] for unit in end['extension']['travel']['marches']+
                      end['extension']['logistics']['convoys']),officer)
            check((officer['alive'],officer['faction_id'],officer['troops'],officer['health'])==(True,'wei',10000,80),officer)
            check(row['terminal_people']==[dict(id=685,owner='wei',alive=True,troops=10000,
                  health=80,assignments=[dict(kind='city_roster',id='changshan',owner='wei')])],row)
            examples['wrong_receipt']=dict(ownership=flip,transition=event,terminal_save_checksum=checksum,
                old_received_city='wei',revised_received_city=None)
            retreat=after['B2-208-10-2026-211','wei:march:204']
            event=raw_row(raw/'matrix'/retreat['run'],88499)
            check((event['action'],event['city'],event['stored_grain'])==('retreat_received','nanxiang',5016),event)
            check(retreat['received_city']=='nanxiang' and retreat['origin_task_evidence']=='not_observed',retreat)
            examples['retreat_receipt']=event
    return examples


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path)
    parser.add_argument('archive',type=Path)
    parser.add_argument('corrected',type=Path)
    args=parser.parse_args()
    print(json.dumps(verify(args.raw,args.archive,args.corrected),indent=2,ensure_ascii=False))
