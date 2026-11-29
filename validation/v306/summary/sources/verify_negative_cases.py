"""Confirm independent derivation rejects invalid raw records using actual examples."""
import argparse
import json
from pathlib import Path

from verify_v306 import jsonl, verify_city, verify_meal


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    source=a.raw/'219-on'
    rows=list(jsonl(source/'events.jsonl.gz'))
    bad=[]
    ration=next(row for row in jsonl(source/'rations.jsonl.gz') if row['kind']=='daily_ration' and row['price'])
    actual=next(row for row in rows if row['kind']=='unit_meal_settled'
                and row['unit_kind']==ration['unit_kind'] and row['unit_id']==ration['unit']
                and row['tick']==ration['tick'])
    verify_meal(ration,actual)
    city=next(row for row in rows if row['kind']=='city_meal_settled')
    verify_city(city)
    for label, callback in (
        ('forged_credit',lambda:verify_meal(dict(ration,after_credit=ration['after_credit']+1),actual)),
        ('false_ration_coverage',lambda:verify_meal(ration,dict(actual,missing_grain=actual['missing_grain']+1))),
        ('warehouse_credit_without_payment',lambda:verify_city(dict(city,grain_after_settlement=1+city['grain_after_settlement']))),
        ('future_weather_claim',lambda:verify_meal(dict(ration,price=dict(ration['price'],published=ration['tick']+1)),actual)),
    ):
        try:
            callback()
        except ValueError as exc:
            bad.append(dict(case=label, result='rejected', reason=str(exc)))
        else:
            raise AssertionError(label)
    a.output.write_text(json.dumps(bad,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    main()
