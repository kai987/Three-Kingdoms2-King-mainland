"""Fold the actual warehouse flow from the first fork to each recorded meal."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import zip_longest
from pathlib import Path
import csv

from v305_verify import check, csv_file, events, read_save
from v3051_verify import save


def line_trace(folder, targets):
    meal=defaultdict(dict)
    by_city=defaultdict(list)
    unit_receipts=[]
    transfers=[]
    sorties=[]
    battle=[]
    for row in events(folder/'events.jsonl.gz'):
        role=row['kind']
        if role=='warehouse_posting':
            if row['city'] in targets and row['resource'] in ('grain','ownership'):
                by_city[row['city']].append(row)
        elif role=='city_meal_settled' and row['city'] in targets:
            meal[row['city']][row['settlement_tick']]=row
        elif role=='unit_meal_settled' and (row.get('refill') or {}).get('actual_received_grain',0):
            if row.get('current_city') in targets:
                unit_receipts.append(row)
        elif role=='convoy_terminal':
            if row['city'] in targets:
                transfers.append(row)
        elif role=='ai_sortie':
            sorties.append(row)
        elif role=='battle_settled':
            battle.append(row['record'])
    return meal,by_city,unit_receipts,transfers,sorties,battle


def account_bridges(root,out):
    points={'nanjun':[650],'wuling':[670,680,700,710],'jiujiang':[680]}
    result=[]
    unit=[]
    transfer=[]
    for version,folder in (
        ('V305',root/'references/v305/raw/matrix/B1-208-10-2026-211'),
        ('V3051',root/'references/v3051/raw/matrix/B1-208-10-2026-211'),
        ('V3052',root/'matrix/B1-208-10-2026-211')):
        meals,postings,refills,receipts,_,_=line_trace(folder,points)
        unit.extend(dict(layer=version,**row) for row in refills)
        transfer.extend(dict(layer=version,**row) for row in receipts)
        for city,ticks in points.items():
            anchor=meals[city][450]
            for tick in ticks:
                row=meals[city][tick]
                relevant=[r for r in postings[city] if anchor['sequence']<r['sequence']<row['sequence']]
                funds=anchor['grain_after_settlement']
                owner=anchor['owner']
                credits=Counter()
                debits=Counter()
                flips=[]
                for post in relevant:
                    # Meal observers publish after the real debit. Stop just
                    # before this installment, keeping its receipt separate.
                    if (post.get('event_tick')==tick and post['category']=='city_consumption'
                            and post['balance_before']==row['grain_before_settlement']):
                        check(post['delta']==-row['paid_grain'],post)
                        break
                    if post['resource']=='ownership':
                        check(owner==post['balance_before'],post)
                        owner=post['balance_after']
                        flips.append(dict(commit=post['commit'],sequence=post['sequence'],owner=owner))
                    else:
                        check(funds==post['balance_before'],(version,city,tick,funds,post))
                        funds=post['balance_after']
                        amount=post['delta']
                        (credits if amount>0 else debits)[post['category']]+=abs(amount)
                check(funds==row['grain_before_settlement'] and owner==row['owner'],(version,city,tick,funds,row))
                result.append(dict(layer=version,city=city,tick=tick,starting_tick=450,starting_grain=anchor['grain_after_settlement'],
                    starting_owner=anchor['owner'],credits=dict(credits),debits=dict(debits),
                    total_credited=sum(credits.values()),total_debited=sum(debits.values()),owner_at_meal=owner,
                    grain_before_meal=funds,resident_due=row['resident_due'],garrison_due=row['garrison_due'],
                    required=row['required_grain'],paid=row['paid_grain'],missing=row['missing_grain'],
                    meal_sequence=row['sequence'],owner_transfers=flips))
    csv_file(out/'red-cliffs-211-account-bridge.csv',result)
    save(out/'red-cliffs-211-local-refill-and-convoy-receipts.json',
         dict(refills=unit,convoy_receipts=transfer))


def compare_212(root,out):
    used=('guangling','xiapi','henan','tianshui')
    by={}
    for label,path in (
        ('B0',root/'references/v305/raw/matrix/B0-208-10-2026-212'),
        ('V3051',root/'references/v3051/raw/matrix/B1-208-10-2026-212'),
        ('V3052',root/'matrix/B1-208-10-2026-212')):
        data=line_trace(path,used)
        by[label]=data
    a,b,c=(by[key] for key in ('B0','V3051','V3052'))
    changed={}
    used_fields={'sortie':('turn','source','target','owner'),'battle':('turn','city_ids','factions')}
    for label,rows in (('sortie',[a[4],b[4],c[4]]),('battle',[a[5],b[5],c[5]])):
        pick=lambda row: {k:row.get(k) for k in used_fields[label]} if row else None
        old,broken,restored=([pick(e) for e in x] for x in rows)
        first=next((i for i,(x,y) in enumerate(zip_longest(old,broken)) if x!=y),None)
        changed[label]=dict(zero_based_index=first,old=old[first],v3051=broken[first],v3052=restored[first],
                            candidate_equals_old_actions=old==restored)
    bodies=[]
    for name,directory in (
        ('B0',root/'references/v305/raw/matrix/B0-208-10-2026-212'),
        ('V3052',root/'matrix/B1-208-10-2026-212')):
        state,*_=read_save(directory/'terminal.save.json.gz')
        bodies.append(state)
    a,c=bodies
    ext_a=a.pop('extension')
    ext_c=c.pop('extension')
    changes=sorted(k for k in ext_a.keys()|ext_c.keys() if ext_a.get(k)!=ext_c.get(k))
    resource_changes=sorted(k for k in ext_a['logistics'] if ext_a['logistics'][k]!=ext_c['logistics'][k])
    save(out/'red-cliffs-212-divergence-and-restoration.json',dict(dependent_actions=changed,
        core_terminal_equal=a==c,terminal_keys=changes,logistics_terminal_keys=resource_changes))


def main():
    cmd=ArgumentParser(description=__doc__)
    cmd.add_argument('root',type=Path)
    cmd.add_argument('output',type=Path)
    args=cmd.parse_args()
    account_bridges(args.root,args.output)
    compare_212(args.root,args.output)


if __name__=='__main__':
    main()
