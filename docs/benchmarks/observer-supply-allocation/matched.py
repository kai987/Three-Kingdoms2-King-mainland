"""Supplementary environmental matching after the fixed primary timeout. No release decision."""
from pathlib import Path
import json
import sys

from study import HERE, RAW, read, check
from schedule import ATTEMPTS, analyze, eligible_preflight, plan, table
from analysis import host_summary, qualified, ready, verify_sample


def precheck(pre):
    idle,_ = host_summary(pre)
    return idle>=25 and pre['end']['load']<=12


def match(hosts):
    idle,load = zip(*(host_summary(h) for h in hosts))
    return (min(idle)>=12 and max(load)<=14 and
            max(idle)-min(idle)<=6 and max(load)-min(load)<=2.5)


def check_stop():
    primary = analyze()
    check(primary,'results')
    assert not primary['latency_passed']
    assert primary['screen']['blocks'][-1].get('timeout')=='R'


def describe(path=RAW/'matched.jsonl'):
    check_stop()
    data = list(map(json.loads,path.read_text().splitlines()))
    assert all(a['host']['end']['ns']<=b['preflight'][0]['start']['ns'] for a,b in zip(data,data[1:]))
    stream = iter(data)
    blocks,first,kept,quiet = [],[],[],[]
    for kind,t,index,order in plan():
        entry = dict(kind=kind,turn=t,index=index,order=order,selected=None,attempts=[])
        blocks.append(entry)
        for attempt in range(ATTEMPTS):
            group = []
            for arm in order:
                row = next(stream)
                assert [row[k] for k in ('kind','turn','block','attempt','arm')]==[kind,t,index,attempt,arm]
                if not eligible_preflight(row,precheck):
                    entry['timeout']=arm
                    break
                assert row['host']['loads'] and row['host']['end']['ns']>row['host']['start']['ns']
                group.append(row)
            if 'timeout' in entry:
                break
            if not attempt:
                first.extend(group)
            hosts = [r['host'] for r in group]
            entry['attempts'].append({r['arm']:host_summary(r['host']) for r in group})
            if match(hosts):
                kept.extend(group)
                entry['selected']=attempt
                entry['strict']=all(qualified(r['host']) and ready(r['preflight'][-1]) for r in group)
                if entry['strict']:
                    quiet.extend(group)
                break
        if 'timeout' in entry:
            break
    assert next(stream,None) is None
    return dict(diagnostic_only=True,blocks=blocks,matched_blocks=len(kept)//3,
                strict_blocks=len(quiet)//3,sessions=sum('data' in r for r in data),
                commands=sum(len(verify_sample(r)) for r in data if 'data' in r),
                first=table(first,False),matched=table(kept,False),strict=table(quiet,False))


def collect(out,base,port):
    from measure import verify,run
    check_stop()
    urls,files = verify(out,base,port)
    with (RAW/'matched.jsonl').open('x') as f:
        run(f,plan(),urls,files,precheck=precheck,accept=match)
    report = describe()
    (HERE/'matched.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Matched blocks',report['matched_blocks'],flush=True)


if __name__=='__main__':
    if len(sys.argv)==1:
        print(json.dumps(describe(),indent=2))
    else:
        collect(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
