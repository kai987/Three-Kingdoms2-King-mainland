"""Export four parallel lines without rewriting either original event order."""
from argparse import ArgumentParser
import csv
import gzip
import json
from pathlib import Path


def export(summary, output):
    audits=json.loads((summary/'data/independent-decision-audit.json').read_bytes())['decisions']
    with (summary/'data/verified-daily-meals.csv').open(newline='',encoding='utf-8') as stream:
        actual=list(csv.DictReader(stream))
    rows=[]
    for arm in ('B1','B2'):
        with gzip.open(summary/'replays'/f'{arm}-decision-events.jsonl.gz','rt',encoding='utf-8') as stream:
            capture={row['sequence']:row for row in map(json.loads,stream)}
        for unit in ('190','219'):
            record=audits[arm][unit]
            def add(track,name,summary_data, *, legacy=None, new=None,tick=None):
                observed=None if new is None else capture[int(new)]
                command=legacy['commit'] if legacy else observed['command']
                sequence=legacy['sequence'] if legacy else observed['ledger_cursor']
                rows.append(dict(arm=arm,march=unit,track=track,stage=name,command=command,
                    tick=tick,previous_legacy_sequence=sequence,
                    legacy_sequence=None if not legacy else sequence,new_capture_sequence=new,
                    observed_phase=observed and observed['phase'],data=summary_data))
            born=record['departure']
            add('physical','departed',dict(source=born['source'],path=born['path'],bag=born['bag'],people=born['people']),
                legacy=born,tick=born['tick'])
            for planner in record['ordinary_planner']:
                add('ai','ordinary_planner',dict(need=planner['need'],windows=planner['windows'],visible=planner['visible']),
                    new=planner['capture'],tick=(planner['command']-1)*10)
            for entry in record['road_planner']:
                add('ai','road_plan_entry',dict(column_visible=entry['column_visible']),
                    new=entry['capture'],tick=(entry['command']-1)*10)
            for review in record['road_target_reviews']:
                add('ai','road_target_review',dict(actual_options=review['result'],evidence=review['evidence']),
                    new=review['sequence'],tick=(review['command']-1)*10)
            if arm=='B1':
                seen=set()
                commands={p['command'] for p in record['ordinary_planner']}
                for row in capture.values():
                    if (row['event']=='road_phase_gate' and row['owner']=='liu_zhang'
                        and row['command'] in commands and row['command'] not in seen):
                        add('ai','road_planner_not_entered',dict(mode=row['route_safety_mode'],road_done=row['road_done']),
                            new=row['sequence'],tick=(row['command']-1)*10)
                        seen.add(row['command'])
            forecast=record['original_refill_forecast']
            refill=record['full_previous_refill']
            add('budget_and_meal','forecast',forecast,new=forecast['sequence'],tick=refill['tick'])
            add('budget_and_meal','physical_refill',refill,new=refill['quote_sequence'],tick=refill['tick'])
            for meal in actual:
                if (meal['arm'],meal['march'])!=(arm,unit):
                    continue
                source={'commit':int(meal['commit']),'sequence':int(meal['historical_sequence'])}
                add('physical','physical_movement',
                    {k:meal[k] for k in ('node','source','target','units','work_before','work_advanced')},
                    legacy=source,tick=int(meal['tick']))
                add('budget_and_meal','actual_meal',
                    {k:meal[k] for k in ('units','rate','required','paid','missing','losses','credit_before','credit_after',
                                        'bag_before','bag_after')},
                    new=int(meal['capture_sequence']),tick=int(meal['tick']))
            for observed in record['original_request_events']:
                add('observation','legacy_observer_request',observed,legacy=observed,tick=observed['tick'])
            if record['next_journey_return']:
                r=record['next_journey_return']
                add('physical','new_return_journey',r,legacy=r,tick=r['tick'])
                f=record['next_journey_refill']
                add('budget_and_meal','successor_refill',f,new=f['quote_sequence'],tick=f['tick'])
    rows.sort(key=lambda r:(r['arm'],int(r['march']),r['command'],r['previous_legacy_sequence'],
                            r['legacy_sequence'] is None,r['new_capture_sequence'] or 0,r['track']))
    with output.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        for row in rows:
            row['data']=json.dumps(row['data'],ensure_ascii=False,sort_keys=True,separators=(',',':'))
            writer.writerow(row)
    return len(rows)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('summary',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    print(f'{export(args.summary,args.output)} timeline references')
