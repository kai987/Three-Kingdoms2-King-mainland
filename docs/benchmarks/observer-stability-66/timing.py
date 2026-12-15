"""Qualification uses only host counters. Selection uses complete browser commands."""
from collections import Counter
import json
from math import isfinite
from statistics import median
from study66 import ARMS, TURNS, RAW, read
from analysis import distribution, ready, host_summary
from schedule import eligible_preflight, ATTEMPTS
from blocks import matched

PASSES=3
ORDERS='KN NK NK KN KN NK'.split()


def confirm(chosen):
    assert chosen=='N'
    for i,order in enumerate('KN NK KN NK KN NK NK KN'.split()):
        yield 'confirm',736,i,order


def screen():
    for kind in ('restore','window'):
        for i in range(6):
            for j,t in enumerate(TURNS):
                yield kind,t,i,(ORDERS[i][::-1] if j%2 else ORDERS[i])

    for kind,orders in [('cold',['KN','NK','NK','KN']*3),('continuous',['KN','NK'])]:
        for i,order in enumerate(orders):
            for j,t in enumerate(TURNS):
                yield kind,t,i,order[::-1] if j%2 else order


def verify_sequence(row,ref):
    points=row['data']['rows']
    n=1 if row['kind']=='cold' else 30
    assert [v['turn'] for v in points]==list(range(row['turn'],row['turn']+n))
    end=row['data']['end']
    assert set(end)=={'rng','save','view'}
    assert all(len(end[k])==64 and int(end[k],16)>=0 for k in ('save','view'))
    assert set(end['rng'])=={'state','draws'} and end['rng']['draws']>=ref['views'][0]['rng']['draws']
    if n==1:
        assert end=={k:ref['views'][0][k] for k in end}
    return points


def samples(row):
    t=row['turn']
    ref=read(f'{t}-K',RAW)
    x=row['data']
    assert x['browser']==ref['browser'] and x['input']==ref['input']
    if row['kind'] in ('cold','continuous'):
        points=verify_sequence(row,ref)
    elif row['kind']=='window':
        points=x['rows']
        for v,w in zip(points,ref['views'],strict=True):
            assert all(v[k]==w[k] for k in ('turn','save','view'))
    else:
        points=x['samples']
        assert len(points)==(4 if row['kind']=='restore' else 3)
        assert all(p['turn']==t and p['checksum']==ref['views'][0]['save'] for p in points)
    assert all(isfinite(p['ms']) and p['ms']>0 for p in points)
    return [p['ms'] for p in points]


def collect(plan,session):
    """Acquisition and verification use the same order and retry decisions."""
    waiting=list(plan)
    records={key:dict(kind=key[0],turn=key[1],index=key[2],order=key[3],
                      attempts=[],accepted=None) for key in waiting}
    first,accepted={},{}
    for cycle in range(PASSES):
        pending=[]
        for key in waiting:
            rec=records[key]
            for attempt in range(ATTEMPTS):
                group=[]
                for arm in key[3]:
                    x=session(key,cycle,attempt,arm)
                    assert (x['kind'],x['turn'],x['block'],x['arm'],x['cycle'],x['attempt'])==(
                        *key[:3],arm,cycle,attempt)
                    assert eligible_preflight(x,ready), 'Incomplete or failed preflight'
                    group.append(x)
                first.setdefault(key,group)
                rec['attempts'].append({v['arm']:host_summary(v['host']) for v in group})
                if matched([v['host'] for v in group]):
                    rec['accepted']=len(rec['attempts'])-1
                    accepted[key]=group
                    break
            else:
                pending.append(key)
        waiting=pending
        if not waiting:
            break
    return list(records.values()),first,accepted


def compare(entry,arm,base='K'):
    a,b=entry[base],entry[arm]
    paired=[y-x for x,y in zip(a['blocks'],b['blocks'],strict=True)]
    return dict(ms=b['median']-a['median'],percent=100*(b['median']/a['median']-1),
                paired=paired,paired_median=median(paired),wins=sum(x<0 for x in paired))


def group_table(observations):
    data={a:distribution(seq) for a,seq in observations.items()}
    out=dict(builds=data,changes={a:compare(data,a) for a in data if a!='K'})
    return out


def table(groups):
    data={}
    for kind,t in sorted({k[:2] for k in groups}):
        block_ids=sorted(k for k in groups if k[:2]==(kind,t))
        rows={arm:[] for arm in sorted(block_ids[0][3])}
        for key in block_ids:
            for row in groups[key]:
                rows[row['arm']].append(samples(row))
        item=group_table(rows)
        if kind=='window':
            def summary(fn):
                return group_table({a:[[fn(v)] for v in seq] for a,seq in rows.items()})
            item['totals']=summary(sum)
            item['positions']={t+i:summary(lambda seq:seq[i]) for i in range(5)}
        data.setdefault(kind,{})[t]=item
    return data


def guard(item,arm,base='K'):
    a,b=(item['builds'][k]['median'] for k in (base,arm))
    return b<=a+max(25,.03*a)


def gates(quiet,arm,mem,profiles,final=False):
    july=quiet['confirm' if final else 'restore'][736]
    a,v=(july['builds'][key] for key in ('K',arm))
    criteria=dict(median=v['median']<=1350,gain=v['median']<=a['median']*.9875,
                  mean=v['mean']<a['mean'],p95=v['p95']<a['p95'],
                  wins=july['changes'][arm]['wins']>=(6 if final else 5),memory=mem[arm]['passed'])
    if final:
        criteria['maximum']=v['maximum']<=a['maximum']*1.10
    else:
        for kind,turns in quiet.items():
            for t,r in turns.items():
                if (kind,t)!=('restore',736):
                    criteria[f'{kind}_{t}']=guard(r,arm)
        window=quiet['window'][736]
        criteria['total']=guard(window['totals'],arm)
        for t,item in window['positions'].items():
            criteria['position_'+str(t)]=guard(item,arm)
    return dict(criteria=criteria,passed=all(criteria.values()),milestone=v['median']<1100,subsecond=v['median']<1000)


def evaluate(stream,mem,profiles,chosen=None):
    plan=list(confirm(chosen) if chosen else screen())
    records,first,kept=collect(plan,lambda *args:next(stream))
    q=table(kept)
    result=dict(blocks=records,first=table(first),quiet=q,complete=len(kept)==len(plan),selected=None)
    if not result['complete']:
        return result
    label='confirm' if chosen else 'restore'
    for kind,turns in q.items():
        n={'confirm':24,'restore':24,'window':30,'cold':12,'continuous':60}[kind]
        assert all(v['n']==n for r in turns.values() for v in r['builds'].values())
    result['july_subsecond']={a:r['median']<1000 for a,r in q[label][736]['builds'].items()}
    checks=result['gates']={a:gates(q,a,mem,profiles,bool(chosen)) for a in (chosen or 'N')}
    winners=[k for k,v in checks.items() if v['passed']]
    result['selected']=min(winners,key=lambda k:q[label][736]['builds'][k]['median'],default=None)
    return result


def analyze(path=RAW/'sessions.jsonl',*,interim=False):
    rows=list(map(json.loads,path.read_text().splitlines()))
    assert all(a['host']['end']['ns']<=b['preflight'][0]['start']['ns'] for a,b in zip(rows,rows[1:]))
    stream=iter(rows)
    mem=read('memory')
    profiles=read('profiles')['736']
    result=dict(screen=evaluate(stream,mem,profiles),retained='K')
    winner=result['screen']['selected']
    if winner and not interim:
        confirmation=result['confirmation']=evaluate(stream,mem,profiles,winner)
        if confirmation['selected']:
            result['retained']=winner
    assert next(stream,None) is None
    finished=[x for x in rows if 'data' in x]
    # Every completed attempt counts for correctness, even an unmatched pair.
    ends=result['sequence_ends']={}
    for row in finished:
        if row['kind'] in ('cold','continuous'):
            key=str(row['turn'])
            actual=row['data']['end']
            assert ends.setdefault(row['kind'],{}).setdefault(key,actual)==actual, (row['kind'],key)
    result['sessions']=len(finished)
    result['commands']=sum(len(samples(x)) for x in finished)
    result['by_build']=Counter(x['arm'] for x in finished)
    return result


if __name__=='__main__':
    print(json.dumps(analyze(),indent=2))
