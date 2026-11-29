"""Controlled real-map cost, deadline and evidence checks, separate from natural runs."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from common import to_json
from v3042_mechanism import maps, line, automatic, wharf
from v3042_verify import relay_stream
from v3043_verify import read_save, city_accounts, events, check, csv_file, sha


def verify_line(root,row):
    evidence=root/row['evidence']
    check(sha(evidence)==row['evidence_sha256'],row['evidence'])
    accounts=city_accounts(read_save(root/row['opening_save'])[0])
    final=city_accounts(read_save(root/row['terminal_save'])[0])
    copies=Counter()
    sequence=0
    for item in events(evidence):
        if item['event']!='city_posting':
            continue
        sequence+=1
        key=item['resource']
        city=accounts[item['city']]
        check(item['posting_seq']==sequence and city[key]==item['balance_before'],item)
        city[key]=item['balance_after']
        if key in ('grain','gold'):
            check(item['balance_before']+item['delta']==city[key]>=0,item)
        copies[key]+=1
    check(final==accounts,row['evidence'])
    if row['facility_version']:
        verified=next(iter(relay_stream(evidence).values()))
        check(verified['input']==row['requested']+row['loaded_rations'] and
              verified['delivery']==row['delivery'] and verified['command_books']==row['books'] and
              verified['escort_days']==row['officer_days'], row['evidence'])
    return dict(group=row['group'],postings=dict(copies),cities=len(accounts),grain_and_gold_closed=True)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    root=args.output
    root.mkdir(parents=True,exist_ok=True)
    maps(root,version=wharf.COST_VERSION)
    rows=[line(root,group,'R05','fuling','badong','shu',13000,options={},version=version,complete=True)
          for group,version in [('S0',0),('S1',wharf.VERSION),('S2',wharf.COST_VERSION)]]
    check(all(r['status']=='complete' and r['opening_sha256']==rows[0]['opening_sha256'] for r in rows),
          'Paired R05 evidence')
    for key in ('delivery','books','officer_days','slot_days','officer_reuse_days','actual_return_tick',
                'route_loss','weather_loss','waiting_and_travel_rations'):
        check(rows[1][key]==rows[2][key],('physical execution changed under select-only rule',key))
    accounts=[verify_line(root,row) for row in rows]
    automatic(root,version=wharf.COST_VERSION)
    csv_file(root/'controlled-lines.csv',rows)
    to_json(root/'controlled-lines.json',rows)
    to_json(root/'controlled-reconciliation.json',dict(status='pass',accounts=accounts))


if __name__=='__main__':
    main()
