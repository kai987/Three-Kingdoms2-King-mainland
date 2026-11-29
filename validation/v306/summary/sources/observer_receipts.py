"""Recompute earlier observation metric definitions on the six V306 run streams."""
from argparse import ArgumentParser
from collections import Counter
import csv
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'v3053/summary/sources'))
from v305_verify import MilitaryRequests, events


def calculate(path):
    ledger=MilitaryRequests(10)
    for row in events(path):
        if row['kind'] in ('military_request_opened','military_request_updated','military_receipt','military_request_closed'):
            ledger.record(row)
    result={}
    for window in ('all','winter'):
        selected=[row for row in ledger.requests.values() if window=='all' or row['winter']]
        summary=Counter()
        for row in selected:
            assert row['requested_grain']==row['credited']+row['remaining']
            cancelled=row['status']=='cancelled_no_longer_needed'
            summary.update(requests=1,denominator=row['requested_grain'],
                current_timely_numerator=row['timely'],original_timely_numerator=row['timely_original'],
                late=row['late'],cancelled_grain=row['remaining'] if cancelled else 0,
                unresolved_closed_grain=row['remaining'] if row['closed'] is not None and not cancelled else 0,
                pending_open_grain=row['remaining'] if row['closed'] is None else 0,
                open_requests=int(row['closed'] is None))
        result[window]=dict(summary)
    return result


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    headers=('pair','arm','window','requests','denominator','current_timely_numerator','original_timely_numerator',
             'late','cancelled_grain','unresolved_closed_grain','pending_open_grain','open_requests')
    with args.output.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=headers)
        writer.writeheader()
        for pair in ('N1','N2','N3'):
            for arm in ('off','on'):
                for window,row in calculate(args.raw/f'{pair}-{arm}'/'events.jsonl.gz').items():
                    writer.writerow(dict(pair=pair,arm=arm,window=window,**row))


if __name__=='__main__':
    main()
