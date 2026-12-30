"""Recompute the prespecified blocks, all input identities and the decision from raw sessions."""
import json
from statistics import median
from study import RAW, ARMS, TURNS
from analysis import ready, qualified, host_summary, verify_sample, stats

ORDERS = ('ARC','RCA','CAR','ACR','CRA','RAC')
ATTEMPTS = 5
TIMEOUT = 1200


def plan():
    for kind, orders in (('restore', ORDERS), ('window', ORDERS[:3])):
        for i in range(len(orders)):
            for j,t in enumerate(TURNS):
                yield kind,t,i,orders[(i+j)%len(orders)]


def confirm():
    for i,order in enumerate('AC CA AC CA AC CA CA AC'.split()):
        yield 'confirm',736,i,order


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


def extract(stream, schedule):
    first, kept, blocks = [], [], []
    for kind,t,i,order in schedule:
        block = dict(kind=kind,turn=t,block=i,order=order,accepted=None,excluded=[])
        blocks.append(block)
        for attempt in range(ATTEMPTS):
            group, violations = [], []
            for arm in order:
                item = next(stream)
                assert [item[k] for k in ('kind','turn','block','attempt','arm')]==[kind,t,i,attempt,arm]
                if not eligible_preflight(item):
                    block['timeout']=arm
                    return first,kept,blocks
                host = item['host']
                if not qualified(host):
                    idle,peak = host_summary(host)
                    violations.append(dict(arm=arm,idle=idle,peak_load=peak))
                group.append(item)
            if not attempt:
                first.extend(group)
            if not violations:
                block['accepted']=attempt
                kept.extend(group)
                break
            block['excluded'].append(violations)
    return first,kept,blocks


def table(rows,confirmation):
    data = {}
    for kind,t,_,_ in (confirm() if confirmation else plan()):
        if t in data.setdefault(kind,{}) or not any(r['kind']==kind and r['turn']==t for r in rows):
            continue
        builds = stats(rows,kind,t,'AC' if confirmation else ARMS)
        changes = {}
        for key in ('CA',) if confirmation else ('RA','CA','CR'):
            c,a = [builds[k] for k in key]
            paired = [x-y for x,y in zip(c['blocks'],a['blocks'],strict=True)]
            changes[key] = dict(delta_ms=c['median']-a['median'],delta_pct=100*(c['median']/a['median']-1),
                                paired_ms=paired,paired_median_ms=median(paired),wins=sum(x<0 for x in paired))
        data[kind][t] = dict(builds=builds,changes=changes)
    return data


def gate(results, confirmation):
    group = results['confirm' if confirmation else 'restore'][736]
    a,c = (group['builds'][k] for k in 'AC')
    tests = dict(absolute=c['median']<=1350,relative=c['median']<=.9875*a['median'],
                 lower_mean=c['mean']<a['mean'],lower_p95=c['p95']<a['p95'],
                 paired_wins=group['changes']['CA']['wins']>=(6 if confirmation else 4))
    if confirmation:
        tests['maximum']=c['maximum']<=1.1*a['maximum']
    else:
        tests['better_than_route']=c['median']<group['builds']['R']['median']
        for kind,cases in results.items():
            for t,case in cases.items():
                if (kind,t)==('restore',736):
                    continue
                before,after = (case['builds'][k]['median'] for k in 'AC')
                tests[f'{kind}_{t}']=after<=before+max(25,.03*before)
    return dict(passed=all(tests.values()),criteria=tests,
                milestone=c['median']<=1250,subsecond=c['median']<1000)


def summarize(stream,confirmation=False):
    first,kept,blocks = extract(stream, confirm() if confirmation else plan())
    report = dict(blocks=blocks,first_attempts=table(first,confirmation),qualified=table(kept,confirmation))
    if any(b['accepted'] is None for b in blocks):
        report['decision']=dict(passed=False,reason='incomplete host-qualified schedule')
    else:
        report['decision']=gate(report['qualified'],confirmation)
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
            result.update(latency_passed=True,selected='C')
    assert next(stream,None) is None
    complete = [r for r in rows if 'data' in r]
    result['sessions']=len(complete)
    result['commands']=sum(len(verify_sample(r)) for r in complete)
    result['breaches']=sum(not qualified(r['host']) for r in complete)
    return result


if __name__=='__main__':
    print(json.dumps(analyze(),indent=2))
