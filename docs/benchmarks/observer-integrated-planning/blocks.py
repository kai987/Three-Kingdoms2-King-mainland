"""Recompute host qualification, four-way contrasts and the frozen selection rule."""
from collections import Counter
import json
from statistics import median

from experiment import RAW, ARMS, TURNS, read
from analysis import ready, qualified, host_summary, distribution, stats, verify_sample
from schedule import ATTEMPTS, TIMEOUT, eligible_preflight

ORDERS = 'ABDC BCAD CDBA DACB'.split()
TARGET = {736:1200,721:1250,181:850,1:750}


def screen():
    for kind,n in (('restore',8), ('window',4)):
        for i in range(n):
            for j,t in enumerate(TURNS):
                yield kind,t,i,ORDERS[(i+j)%len(ORDERS)]


def confirm(arm):
    for i,order in enumerate('AX XA AX XA AX XA XA AX'.split()):
        yield 'confirm',736,i,order.replace('X',arm)


def matched(hosts):
    idle,load = zip(*(host_summary(v) for v in hosts))
    return (all(qualified(v) for v in hosts) and max(idle)-min(idle)<=8 and max(load)-min(load)<=3)


def extract(stream,plan):
    first,kept,blocks = [],[],[]
    for kind,t,i,order in plan:
        entry=dict(kind=kind,turn=t,block=i,order=order,accepted=None,attempts=[])
        blocks.append(entry)
        for index in range(ATTEMPTS):
            group=[]
            for arm in order:
                x=next(stream)
                assert [x[k] for k in ('kind','turn','block','attempt','arm')]==[kind,t,i,index,arm]
                if not eligible_preflight(x,ready):
                    entry['timeout']=arm
                    return first,kept,blocks
                group.append(x)
            if index==0:
                first.extend(group)
            entry['attempts'].append({x['arm']:host_summary(x['host']) for x in group})
            if matched([x['host'] for x in group]):
                entry['accepted']=index
                kept.extend(group)
                break
    return first,kept,blocks


def differences(builds):
    control=builds['A']
    changes={}
    for k,v in builds.items():
        if k=='A':
            continue
        pairs=[y-x for x,y in zip(control['blocks'],v['blocks'],strict=True)]
        changes[k]=dict(ms=v['median']-control['median'],percent=100*(v['median']/control['median']-1),
                        paired=pairs,paired_median=median(pairs),wins=sum(d<0 for d in pairs))
    result=dict(builds=builds,changes=changes)
    if len(builds)==4:
        effects=[d-b-c+a for a,b,c,d in zip(*(builds[k]['blocks'] for k in ARMS),strict=True)]
        result['interaction']=dict(blocks=effects,median=median(effects))
    return result


def table(rows,arms):
    data={}
    for kind,t in dict.fromkeys((r['kind'],r['turn']) for r in rows):
        record=differences(stats(rows,kind,t,arms))
        if kind=='window':
            samples={a:[verify_sample(r) for r in rows if (r['kind'],r['turn'],r['arm'])==(kind,t,a)]
                     for a in arms}
            def summary(fn):
                return differences({a:distribution([[fn(seq)] for seq in sets]) for a,sets in samples.items()})
            record['totals']=summary(sum)
            record['positions']={t+i:summary(lambda seq:seq[i]) for i in range(5)}
        data.setdefault(kind,{})[t]=record
    return data


def margin(row,arm):
    a,b = (row['builds'][k]['median'] for k in ('A',arm))
    return b<=a+max(25,.03*a)


def gates(table,arm,memory,confirmation=False):
    primary=table['confirm' if confirmation else 'restore'][736]
    a,b=(primary['builds'][k] for k in ('A',arm))
    checks=dict(absolute=b['median']<=1350,relative=b['median']<=.9875*a['median'],
                mean=b['mean']<a['mean'],p95=b['p95']<a['p95'],
                wins=primary['changes'][arm]['wins']>=6,memory=memory[arm]['passed'])
    if confirmation:
        checks['maximum']=b['maximum']<=1.10*a['maximum']
    else:
        for kind in ('restore','window'):
            for turn,row in table[kind].items():
                if (kind,turn)!=('restore',736):
                    checks[f'{kind}_{turn}']=margin(row,arm)
        seq=table['window'][736]
        checks['july_total']=margin(seq['totals'],arm)
        for turn,row in seq['positions'].items():
            checks[f'position_{turn}']=margin(row,arm)
    return dict(passed=all(checks.values()),checks=checks,subsecond=b['median']<1000)


def compare(stream,memory,arm=None):
    plan=list(confirm(arm) if arm else screen())
    first,kept,blocks=extract(stream,plan)
    arms='A'+arm if arm else ARMS
    complete=len(blocks)==len(plan) and all(b['accepted'] is not None for b in blocks)
    quiet=table(kept,arms)
    report=dict(complete=complete,blocks=blocks,first=table(first,arms),quiet=quiet,selected=None)
    if not complete:
        report['reason']='Incomplete quiet blocks'
        return report
    for row in quiet.get('restore',{}).values():
        assert all(build['n']==24 for build in row['builds'].values())
    report['targets']={t:{a:r['builds'][a]['median']<=TARGET[t] for a in arms}
                       for t,r in quiet['confirm' if arm else 'restore'].items()}
    results=report['gates']={a:gates(quiet,a,memory,arm is not None) for a in arms[1:]}
    july=quiet['confirm' if arm else 'restore'][736]['builds']
    report['selected']=min((a for a,v in results.items() if v['passed']),default=None,
                           key=lambda a:(july[a]['median'],july[a]['p95'],a))
    return report


def analyze(path=RAW/'sessions.jsonl', *, interim=False):
    rows=list(map(json.loads,path.read_text().splitlines()))
    assert all(a['host']['end']['ns']<=b['preflight'][0]['start']['ns'] for a,b in zip(rows,rows[1:]))
    memory=read('memory')
    stream=iter(rows)
    result=dict(screen=compare(stream,memory),retained='A')
    choice=result['screen']['selected']
    if choice and not interim:
        decision=compare(stream,memory,choice)
        result['confirmation']=decision
        if decision['selected']:
            result['retained']=choice
    assert next(stream,None) is None
    data=[row for row in rows if 'data' in row]
    result['sessions']=len(data)
    result['commands']=sum(len(verify_sample(r)) for r in data)
    result['by_build']=Counter(r['arm'] for r in data)
    return result


if __name__=='__main__':
    print(json.dumps(analyze(),indent=2))
