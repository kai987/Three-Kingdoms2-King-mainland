"""Recompute the prespecified blocks, all input identities and the decision from raw sessions."""
import json
from statistics import median
from study import RAW, ARMS, TURNS
from analysis import ready, qualified, host_summary, verify_sample, stats

ORDERS = 'AB BA BA AB AB BA'.split()
ATTEMPTS = 5
TIMEOUT = 1200


def plan():
    for kind, orders in (('restore', ORDERS), ('window', ORDERS[:4])):
        for i, order in enumerate(orders):
            for j,t in enumerate(TURNS):
                yield kind,t,i,order[::-1] if j%2 else order


def confirm():
    for i,order in enumerate('AB BA AB BA AB BA BA AB'.split()):
        yield 'confirm',736,i,order


def precheck(pre):
    idle,_ = host_summary(pre)
    return idle>=25 and pre['end']['load']<=12


def match(hosts):
    idle,load = zip(*(host_summary(h) for h in hosts))
    return (min(idle)>=12 and max(load)<=14 and
            max(idle)-min(idle)<=6 and max(load)-min(load)<=2.5)


def confirm_match(hosts):
    return match(hosts) and all(map(qualified, hosts))


def eligible_preflight(row, precheck=ready):
    pre = row['preflight']
    assert all(p['end']['ns']-p['start']['ns']>=2_000_000_000 for p in pre)
    assert all(not precheck(p) for p in pre[:-1])
    if row.get('timeout'):
        assert not precheck(pre[-1]) and pre[-1]['end']['ns']-pre[0]['start']['ns']>=TIMEOUT*10**9
        return False
    assert precheck(pre[-1]) and row['host']['start']==pre[-1]['end']
    assert row['host']['end']['ns']>row['host']['start']['ns'] and row['host']['loads']
    return True


def extract(stream, schedule, confirmation=False):
    first, kept, quiet, blocks = [], [], [], []
    for kind,t,i,order in schedule:
        block = dict(kind=kind,turn=t,block=i,order=order,accepted=None,quiet=False,telemetry=[])
        blocks.append(block)
        for attempt in range(ATTEMPTS):
            pair = []
            for arm in order:
                item = next(stream)
                assert [item[k] for k in ('kind','turn','block','attempt','arm')]==[kind,t,i,attempt,arm]
                if not eligible_preflight(item, ready if confirmation else precheck):
                    block['timeout']=arm
                    return first,kept,quiet,blocks
                pair.append(item)
            if not attempt:
                first.extend(pair)
            hosts = [v['host'] for v in pair]
            block['telemetry'].append({v['arm']:host_summary(v['host']) for v in pair})
            if (confirm_match if confirmation else match)(hosts):
                block['accepted']=attempt
                kept.extend(pair)
                block['quiet'] = all(ready(v['preflight'][-1]) and qualified(v['host']) for v in pair)
                if block['quiet']:
                    quiet.extend(pair)
                break
    return first,kept,quiet,blocks


def balanced(blocks,confirmation):
    expected = list(confirm() if confirmation else plan())
    if len(blocks)!=len(expected) or any(b['accepted'] is None for b in blocks):
        return False
    if confirmation:
        return all(b['quiet'] for b in blocks)
    for kind,count in (('restore',2),('window',1)):
        for t in TURNS:
            for order in ('AB','BA'):
                if sum(b['quiet'] for b in blocks if (b['kind'],b['turn'],b['order'])==(kind,t,order))<count:
                    return False
    return True


def table(rows,confirmation):
    data = {}
    for kind,t,_,_ in (confirm() if confirmation else plan()):
        if t in data.setdefault(kind,{}) or not any(r['kind']==kind and r['turn']==t for r in rows):
            continue
        builds = stats(rows,kind,t,ARMS)
        a,b = builds['A'],builds['B']
        paired = [y-x for x,y in zip(a['blocks'],b['blocks'],strict=True)]
        delta = dict(delta_ms=b['median']-a['median'],delta_pct=100*(b['median']/a['median']-1),
                     paired_ms=paired,paired_median_ms=median(paired),wins=sum(x<0 for x in paired))
        data[kind][t] = dict(builds=builds,changes={'BA':delta})
    return data


def gate(results, confirmation):
    group = results['confirm' if confirmation else 'restore'][736]
    a,c = (group['builds'][k] for k in 'AB')
    tests = dict(absolute=c['median']<=1350,relative=c['median']<=.9875*a['median'],
                 lower_mean=c['mean']<a['mean'],lower_p95=c['p95']<a['p95'],
                 paired_wins=group['changes']['BA']['wins']*4>=3*len(a['blocks']))
    if confirmation:
        tests['maximum']=c['maximum']<=1.1*a['maximum']
    else:
        for kind,cases in results.items():
            for t,case in cases.items():
                if (kind,t)==('restore',736):
                    continue
                before,after = (case['builds'][k]['median'] for k in 'AB')
                tests[f'{kind}_{t}']=after<=before+max(25,.03*before)
    return dict(passed=all(tests.values()),criteria=tests,
                milestone=c['median']<=1200,subsecond=c['median']<1000)


def summarize(stream,confirmation=False):
    first,kept,quiet,blocks = extract(stream, confirm() if confirmation else plan(),confirmation)
    report = dict(blocks=blocks,first=table(first,confirmation),matched=table(kept,confirmation),
                  quiet=table(quiet,confirmation))
    if balanced(blocks,confirmation):
        report['decision']=gate(report['quiet'],confirmation)
    else:
        report['decision']=dict(passed=False,reason='incomplete matched or quiet schedule')
    return report


def analyze(path=RAW/'sessions.jsonl',*,interim=False):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert all(a['host']['end']['ns']<=b['preflight'][0]['start']['ns'] for a,b in zip(rows,rows[1:]))
    stream = iter(rows)
    screen = summarize(stream)
    result = dict(screen=screen,latency_passed=False,selected=None)
    if screen['decision']['passed'] and not interim:
        result['confirmation']=summarize(stream,True)
        if result['confirmation']['decision']['passed']:
            result.update(latency_passed=True,selected='B')
    assert next(stream,None) is None
    complete = [r for r in rows if 'data' in r]
    result['sessions']=len(complete)
    result['commands']=sum(len(verify_sample(r)) for r in complete)
    result['breaches']=sum(not qualified(r['host']) for r in complete)
    return result


if __name__=='__main__':
    print(json.dumps(analyze(),indent=2))
