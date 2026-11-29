"""Pair original city deadlines and occupied return slots against V305 raw evidence."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from v305_verify import check, csv_file, events, read_json, read_save, sha, verify_run


def review(root, reference, protocol, output):
    files=protocol['fixed_reference_sha256']
    inputs={}
    for name,checksum in files.items():
        path=reference/name
        check(sha(path)==checksum,path)
        with path.open(encoding='utf-8',newline='') as stream:
            inputs[path.stem]=list(csv.DictReader(stream))
    targets=defaultdict(list)
    returning=defaultdict(list)
    for row in inputs['spatial-grain-capability-funnel']:
        targets[row['checkpoint_sha256']].append(row)
    for row in inputs['source-task-blockers']:
        if int(row['surplus'])<=0 or int(row['personally_qualified_available'])<=0:
            continue
        for ident,status,delivered in zip(*(json.loads(row[key]) for key in
                ('convoy_ids','phases','cargo_delivered')),strict=True):
            if status=='returning' and delivered:
                returning[row['checkpoint_sha256']].append((row['owner'],row['source'],ident))
    check(sum(map(len,targets.values()))==protocol['history']['fixed_expected'],'Fixed target count')
    check(sum(map(len,returning.values()))==protocol['history']['return_expected'],'Returning sample count')
    city,slots=[],[]
    for meta in read_json(root/'completed.json'):
        case=meta['case']
        checksum=case['input_sha256']
        label=case['fixture_id']
        verify_run(root,meta)
        ledger=list(events(root/case['id']/'events.jsonl.gz'))
        physical=defaultdict(list)
        due={}
        arrivals={}
        for row in ledger:
            if row['kind']=='city_meal_settled':
                due[row['owner'],row['city'],row['event_turn']+1]=row
            elif row['kind']=='convoy_delivery':
                physical[row['owner'],row['target']].append((row['turn'],row['cargo']['grain']))
            elif row['kind']=='convoy_terminal':
                arrivals[row['id']]=row
        for target in targets[checksum]:
            key=target['owner'],target['target']
            deadline=int(target['turn'])+int(target['first_uncovered_in'])
            payment=due.get((*key,deadline))
            city.append(dict(group=case['group'],checkpoint=label,input_sha256=checksum,owner=key[0],city=key[1],
                deadline=deadline,original_projection=int(target['first_uncovered_grain']),
                outcome='observed' if payment is not None else 'unobserved',
                required=payment['required_grain'] if payment is not None else None,
                paid=payment['paid_grain'] if payment is not None else None,
                missing=payment['missing_grain'] if payment is not None else None,
                actual_physical_grain=sum(grain for turn,grain in physical[key] if turn<deadline)))
        before,_,_=read_save(root/case['id']/'opening.save.json.gz')
        terminal,_,_=read_save(root/case['id']/'terminal.save.json.gz')
        active={row['id']:row for row in before['extension']['logistics']['convoys']}
        still={row['id']:row for row in terminal['extension']['logistics']['convoys']}
        for owner,source,ident in returning[checksum]:
            opening=active.get(ident)
            check(opening and (opening['owner'],opening['source'],opening['status'])==(owner,source,'returning'),
                  ('Original return occupation absent',label,owner,source,ident))
            detail=arrivals.get(ident)
            slots.append(dict(group=case['group'],checkpoint=label,input_sha256=checksum,owner=owner,source=source,
                convoy=ident,opening_status='returning',
                terminal_status='active' if ident in still else detail['outcome'] if detail else 'removed_unmatched',
                received_city=detail.get('city') if detail else None,end_tick=detail.get('end_tick') if detail else None,
                reusable_turn=detail.get('reusable_turn') if detail else None))
    counts=Counter((row['group'],row['outcome']) for row in city)
    comparisons=[]
    for left,right in protocol['paired_comparisons']:
        fields=('checkpoint','owner','city','deadline')
        a={tuple(row[key] for key in fields):row for row in city if row['group']==left}
        b={tuple(row[key] for key in fields):row for row in city if row['group']==right}
        check(a.keys()==b.keys(),(left,right))
        paired=[key for key in a if a[key]['outcome']==b[key]['outcome']=='observed']
        comparisons.append(dict(control=left,candidate=right,expected=len(a),paired=len(paired),
            control_missing=sum(a[key]['missing'] for key in paired),
            candidate_missing=sum(b[key]['missing'] for key in paired)))
    csv_file(output/'fixed-first-meal.csv',city)
    csv_file(output/'fixed-return-slots.csv',slots)
    csv_file(output/'fixed-pairs.csv',comparisons)
    status={group:dict(targets=counts[group,'observed']+counts[group,'unobserved'],
                       observed=counts[group,'observed'],slots=sum(row['group']==group for row in slots))
            for group in protocol['arms']}
    (output/'fixed-coverage.json').write_text(json.dumps(status,indent=2)+'\n')
    return status


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path)
    parser.add_argument('original',type=Path)
    parser.add_argument('protocol',type=Path)
    parser.add_argument('summary',type=Path)
    args=parser.parse_args()
    print(review(args.raw,args.original,read_json(args.protocol),args.summary))


if __name__=='__main__':
    main()
