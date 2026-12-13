"""Summarize scheduled first attempts and host-qualified matched blocks without a new gate."""
from statistics import median
import json

from analysis import analyze, screen_plan, extract, stats, contrasts, host_summary, qualified
from parity import ARMS, TURNS, RAW, HERE, read


def rows(name):
    return [json.loads(line) for line in (RAW/name).read_text().splitlines()]


def series(data):
    result = {}
    for kind in ('restore','window'):
        cases = result[kind] = {}
        for t in TURNS:
            subset = [s for s in data if (s['kind'],s['turn'])==(kind,t)]
            if not subset:
                continue
            builds = stats(subset,kind,t,ARMS)
            deltas = {}
            c = builds['A']
            for arm in 'RFB':
                v = builds[arm]
                paired = [x-y for x,y in zip(v['blocks'],c['blocks'],strict=True)]
                deltas[arm] = dict(median_ms=v['median']-c['median'],
                                   median_pct=100*(v['median']/c['median']-1),
                                   paired_median_ms=median(paired),
                                   wins=sum(d<0 for d in paired))
            cases[t] = dict(blocks=[s['block'] for s in subset if s['arm']=='A'],
                            builds=builds,changes=deltas,contrasts=contrasts(builds))
    return result


def describe():
    primary = analyze()
    assert not primary['latency_passed'] and primary['host_stop']=='two load breaches in one matched block'
    assert json.loads(json.dumps(primary))==read('results',HERE)
    primary_rows = rows('sessions.jsonl')
    remaining = rows('remaining.jsonl')
    actual = primary_rows + remaining
    assert all(a['host']['end']['ns']<=b['preflight'][0]['start']['ns'] for a,b in zip(actual,actual[1:]))
    kept,first,blocks = [],[],[]
    schedule = list(screen_plan())
    it = iter(primary_rows)
    timeout = False
    for i, case in enumerate(schedule):
        if i==4:
            assert next(it,None) is None
            it = iter(remaining)
        accepted,excluded,stop = extract(it,[case])
        assert not stop if i<3 else (stop==primary['host_stop'] if i==3 else True)
        kept.extend(accepted)
        attempted = excluded+accepted
        initial = [s for s in attempted if s['attempt']==0]
        if len(initial)==4:
            first.extend(initial)
        failures=[]
        for s in attempted:
            if not qualified(s['host']):
                idle,load=host_summary(s['host'])
                failures.append(dict(arm=s['arm'],attempt=s['attempt'],idle=idle,peak_load=load))
        kind,t,idx,order = case
        blocks.append(dict(kind=kind,turn=t,block=idx,order=order,reason=stop,
                           accepted=accepted[0]['attempt'] if accepted else None,
                           failed_sessions=failures))
        if stop=='preflight timeout':
            timeout=True
            break
    assert next(it,None) is None
    assert len(first)==96 or timeout
    return dict(diagnostic_only=True,finished=len(blocks)==24 and not timeout,
                sessions=sum('data' in s for s in actual),kept_sessions=len(kept),
                blocks=blocks, first_attempts=series(first),load_qualified=series(kept))


if __name__=='__main__':
    print(json.dumps(describe(),indent=2))
