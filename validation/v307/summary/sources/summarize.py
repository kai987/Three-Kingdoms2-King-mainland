"""Derive concise CSV and responsibility ledgers from the sealed V307 evidence."""
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
CHECKS=ROOT/'summary/checks'
DATA=ROOT/'summary/data'


def read(path):
    return json.loads(path.read_bytes())


def read_rows(path):
    with (gzip.open(path,'rt',encoding='utf8') if path.suffix=='.gz' else path.open(encoding='utf8')) as file:
        return [json.loads(x) for x in file]


def dump(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def table(name, rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with (DATA/name).open('w',encoding='utf8',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=fields,lineterminator='\n')
        writer.writeheader()
        writer.writerows({k:json.dumps(v,ensure_ascii=False,separators=(',',':')) if isinstance(v,(list,dict)) else v
                          for k,v in row.items()} for row in rows)


def reports():
    results=read(CHECKS/'local-window.json')
    gates=read(CHECKS/'local-gates.json')
    arms,cities,decisions,matched,responsibility,requests=[],[],[],[],[],[]
    for case,variants in results.items():
        for arm,row in variants.items():
            ident=dict(case=case,arm=arm)
            arms.append(dict(ident,**row['costs']))
            for city,metrics in sorted(row['cities'].items()):
                cities.append(dict(ident,city=city,**metrics))
            arms_path=ROOT/'raw/local'/case/arm
            opening=read(arms_path/'opening-assets.json')
            terminal=read(arms_path/'terminal-assets.json')
            open_convoys=[unit for unit in terminal['units'] if unit['kind']=='convoy']
            responsibility.append(dict(ident,opening_request_summary=opening['observed_open_requests'],
                prior_full_episode_history=None,open_marches=[dict(original=t['identity'],state=t['open'],
                    responsibility=t['responsibility']) for t in row['tasks'] if t['open']],
                open_convoys=open_convoys,start_staging=opening['postings'],end_staging=terminal['postings'],
                actual_roads=terminal['route_responsibilities']))
            raw=read_rows(arms_path/'events.jsonl.gz')
            by_request={}
            for e in raw:
                if e['kind']!='v307_window_request':
                    continue
                key=e['owner'],e['army']
                facts=dict(ident,**e)
                requests.append(facts)
                if e['event']=='military_request_opened':
                    by_request[key]=[facts]
                elif key in by_request:
                    by_request[key].append(facts)
                    if e['event']=='military_request_closed':
                        del by_request[key]
            responsibility[-1]['observed_window_open_episodes']=list(by_request.values())
            for t in row['tasks']:
                for event in t['affected']:
                    facts=event['relay']
                    decisions.append(dict(ident,unit=event['unit_id'],original=t['identity'],node=event['city'],
                        result=event['decision'],decision_tick=event['tick'],allowance=facts['allowance'],
                        basic_deficit=facts['basic'],bag=facts['bag'],credit=facts['credit'],
                        chosen_convoy=event['chosen_convoy'],evaluations=event['rescues'],exit=event['exit']['city'] if event['exit'] else None,
                        exited_route=event['exit']['quote']['path'] if event['exit'] else None,
                        actual_receipt=t['returned'],first_return_meal=t['actual_return_meals'][0] if t['actual_return_meals'] else None,
                        liability=t['responsibility']))
    for ref,contents in gates['comparisons'].items():
        for case, rows in contents['tasks'].items():
            matched.extend(dict(case=case,reference_arm=ref,candidate_arm='D',**r) for r in rows)
    for name,rows in (('window-totals.csv',arms),('city-consumption.csv',cities),
                      ('new-decisions.csv',decisions),('matched-original-tasks.csv',matched)):
        table(name,rows)
    dump(DATA/'open-responsibilities.json',responsibility)
    with gzip.open(DATA/'actual-window-request-traces.json.gz','wt',encoding='utf8') as out:
        json.dump(requests,out,ensure_ascii=False,separators=(',',':'))
    compare=[]
    for case,record in gates['performance'].items():
        for arm,metrics in record['arms'].items():
            for s in metrics['samples']:
                compare.append(dict(case=case,arm=arm,**s))
    table('timing-samples.csv',compare)


def execution():
    mechanism=ROOT/'raw/mechanism'
    py,ru=(read_rows(mechanism/f) for f in ('python-06.jsonl','rust-02.jsonl'))
    compact_byte_differences=0
    for left,right in zip(py,ru,strict=True):
        if left==right:
            continue
        assert left['kind']==right['kind']=='load_entered' and left['compact'] and right['compact']
        assert left['checksum']!=right['checksum']
        assert {k:v for k,v in left.items() if k!='checksum'}=={k:v for k,v in right.items() if k!='checksum'}
        compact_byte_differences+=1
    invocations=[]
    for p in sorted(mechanism.glob('*.jsonl')):
        rows=read_rows(p)
        count=Counter(r['kind'] for r in rows)
        days=sum(r.get('calendar_days',r.get('market_days',0)) for r in rows if r['kind']=='committed')
        log=p.with_suffix('.log')
        raw_log=log.read_text() if log.exists() else gzip.decompress(log.with_suffix('.log.gz').read_bytes()).decode()
        success='\nOK' in raw_log or p.name=='cross-load.jsonl' and (
            ROOT/'raw/cross-load/cross-load.json').is_file()
        invocations.append(dict(file=p.name,calendar_days=days,independent_microdays=0,
           states_advanced=days//10,counts=dict(count),status='passed' if success else 'failed'))
    assert len(invocations)<=24
    historical=defaultdict(Counter)
    attempt1=0
    for r in read_rows(ROOT/'raw/advancement.jsonl'):
        historical[r['stage']][r['phase']]+=1
        attempt1+=r['phase']=='entered' and r['attempt']==1
    assert historical['local']['entered']==48 and historical['performance']['entered']==28
    assert attempt1==76
    report=dict(historical_and_performance=dict(historical,natural=dict(entered=0,committed=0,sealed=0,status='not_run')),
                synthetic=dict(invocations=invocations,compact_envelope_byte_differences=compact_byte_differences,
                    decoded_command_and_state_trace_pairs=len(py),same_except_compact_encoding=True),
                retry_count=0,offline_recalculation_only=True)
    dump(CHECKS/'execution-counts.json',report)


if __name__=='__main__':
    reports()
    execution()
