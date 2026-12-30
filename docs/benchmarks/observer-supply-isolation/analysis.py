"""Recompute load eligibility first, then compare the four blinded timing streams."""
from math import ceil, isfinite
from statistics import mean, median
import json
from parity import ARMS, RAW, TURNS, read

ORDERS = ('ARBF', 'RFAB', 'FBRA', 'BAFR')


def screen_plan():
    for i in range(4):
        for j, turn in enumerate(TURNS):
            yield 'restore', turn, i, ORDERS[(i+j) % 4]
    for i in range(2):
        for turn in TURNS:
            yield 'window', turn, i, ('ARBF','FBRA')[i]


def confirmation_plan(winner):
    for i, pair in enumerate('AX XA AX XA AX XA XA AX'.split()):
        yield 'confirm', 736, i, pair.replace('X',winner)


def host_summary(session):
    start, end = session['start'], session['end']
    assert start['ns'] < end['ns']
    delta = [(b-a) % 2**32 for a,b in zip(start['ticks'],end['ticks'],strict=True)]
    idle = delta[2] * 100 / sum(delta)
    load = max([start['load'],end['load'],*session.get('loads',[])])
    return idle, load


def ready(pre):
    idle, _ = host_summary(pre)
    return idle>=40 and pre['end']['load']<=10


def qualified(session):
    idle, load = host_summary(session)
    return idle>=25 and load<=12


def verify_sample(row):
    ref = read(str(row['turn'])+'-A')
    observed = row['data']
    assert observed['browser']==ref['browser'] and observed['input']==ref['input']
    if row['kind']=='window':
        samples = observed['rows']
        for x,y in zip(samples,ref['views'],strict=True):
            assert all(x[k]==y[k] for k in ('turn','view','save'))
    else:
        samples = observed['samples']
        assert len(samples)==3
        for x in samples:
            assert x['turn']==row['turn'] and x['checksum']==ref['views'][0]['save']
    assert all(isfinite(x['ms']) and x['ms']>0 for x in samples)
    return [x['ms'] for x in samples]


def extract(rows, plan):
    """Only exogenous host counters select a block. Check every receipt, even for a rejected block."""
    kept, excluded = [], []
    for kind,turn,block,order in plan:
        for attempt in range(2):
            group = []
            for arm in order:
                row = next(rows)
                assert [row[k] for k in ('kind','turn','block','attempt','arm')]==[kind,turn,block,attempt,arm]
                pre = row['preflight']
                assert all(p['end']['ns']-p['start']['ns']>=2_000_000_000 for p in pre)
                assert all(not ready(p) for p in pre[:-1])
                if row.get('timeout'):
                    assert not ready(pre[-1]) and pre[-1]['end']['ns']-pre[0]['start']['ns']>=600_000_000_000
                    return kept, excluded+group, 'preflight timeout'
                assert ready(pre[-1])
                assert row['host']['start']==pre[-1]['end']
                verify_sample(row)
                group.append(row)
            if all(qualified(s['host']) for s in group):
                kept.extend(group)
                break
            excluded.extend(group)
        else:
            return kept, excluded, 'two load breaches in one matched block'
    return kept, excluded, None


def distribution(samples):
    values = sorted(v for block in samples for v in block)
    return dict(n=len(values), median=median(values), mean=mean(values),
                p95=values[ceil(.95*len(values))-1], maximum=max(values),
                blocks=[median(block) for block in samples])


def stats(rows,kind,turn,arms):
    return {arm:distribution([verify_sample(r) for r in rows if
            (r['kind'],r['turn'],r['arm'])==(kind,turn,arm)]) for arm in arms}


def contrasts(results):
    changes = {'R-A':[], 'F-A':[], 'B-R':[], 'B-F':[], 'interaction':[]}
    for a,r,f,b in zip(*(results[arm]['blocks'] for arm in ARMS), strict=True):
        for out,diff in zip(changes.values(),(r-a, f-a, b-r, b-f, b-r-f+a),strict=True):
            out.append(diff)
    return {k:dict(paired_ms=v,median_ms=median(v)) for k,v in changes.items()}


def july(a,b,confirm=False):
    wins = sum(x>y for x,y in zip(a['blocks'],b['blocks'],strict=True))
    tests = dict(median=b['median']<=1350, relative=b['median']<=.9875*a['median'],
                 mean=b['mean']<a['mean'], p95=b['p95']<a['p95'], wins=wins>=(6 if confirm else 3))
    if confirm:
        tests['maximum']=b['maximum']<=1.1*a['maximum']
    return dict(paired_wins=wins,change_pct=100*(b['median']/a['median']-1),tests=tests,
                at_1250=b['median']<=1250,below_1000=b['median']<1000,passed=all(tests.values()))


def screen(rows):
    summaries = {}
    for kind in ('restore','window'):
        summaries[kind] = {}
        for t in TURNS:
            res = stats(rows,kind,t,ARMS)
            summaries[kind][t] = dict(builds=res, effects=contrasts(res))
    tests = {}
    j = summaries['restore'][736]['builds']
    for arm in 'RFB':
        checks = july(j['A'],j[arm])
        limits = {}
        for kind, cases in summaries.items():
            for t, summary in cases.items():
                if kind=='restore' and t==736:
                    continue
                a,b = [summary['builds'][k]['median'] for k in ['A',arm]]
                limits[f'{kind}-{t}']=b<=a+max(25,.03*a)
        tests[arm]=dict(july=checks,other=limits,passed=checks['passed'] and all(limits.values()))
    winner = min((a for a in 'RFB' if tests[a]['passed']),key=lambda a:j[a]['median'],default=None)
    return dict(**summaries,tests=tests,selected=winner)


def analyze(path=RAW/'sessions.jsonl', *, interim=False):
    actual = [json.loads(line) for line in path.read_text().splitlines()]
    assert all(a['host']['end']['ns']<=b['preflight'][0]['start']['ns'] for a,b in zip(actual,actual[1:]))
    rows = iter(actual)
    kept,rejected,stop = extract(rows,screen_plan())
    result = dict(latency_passed=False)
    if stop is None:
        result.update(screen(kept))
        if result['selected'] and not interim:
            arm = result['selected']
            fresh,more,stop = extract(rows,confirmation_plan(arm))
            kept.extend(fresh)
            rejected.extend(more)
            if not stop:
                res = stats(fresh,'confirm',736,'A'+arm)
                checks = july(res['A'],res[arm],True)
                result['confirm']=dict(builds=res,checks=checks)
                result['latency_passed']=checks['passed']
    if stop:
        result['host_stop']=stop
        # Keep fully matched blocks visible. No promotion on a partial schedule.
        result['partial']={k:{t:stats(kept,k,t,ARMS) for t in TURNS
                              if any(s['turn']==t and s['kind']==k for s in kept)}
                           for k in ('restore','window')}
    assert next(rows,None) is None
    eligible=[host_summary(r['host']) for r in kept]
    result['host']=dict(kept=len(kept),excluded=len(rejected),
                        breaches=sum(not qualified(r['host']) for r in rejected),
                        min_idle=min((a for a,_ in eligible),default=None),
                        max_load=max((b for _,b in eligible),default=None),
                        waits=sum(len(r['preflight'])-1 for r in actual))
    return result


if __name__=='__main__':
    print(json.dumps(analyze(),indent=2))
