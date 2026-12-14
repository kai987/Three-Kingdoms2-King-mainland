"""Post-decision measurements. No path from these samples to runtime selection."""
import json
from pathlib import Path
import sys
import time

import driver60 as driver
from study60 import ARMS, HERE, RAW, REVS, read, campaigns, workers, check, profiles, memory
from timing import analyze, collect, screen, table, samples, ready

LOG = RAW/'postdecision.jsonl'


def decision():
    result = analyze()
    check(result, 'results')
    assert result['retained'] == read('retained')['arm'] == 'E'
    assert result['commands'] == 0 and not result['screen']['complete']
    assert result['screen']['blocks'][0]['timeout'] == 'E'


def verify():
    decision()
    rows = list(map(json.loads, LOG.read_text().splitlines()))
    previous = json.loads((RAW/'sessions.jsonl').read_bytes())['preflight'][-1]['end']['ns']
    for row in rows:
        assert row['preflight'][0]['start']['ns'] >= previous
        previous = row.get('host', row['preflight'][-1])['end']['ns']
    stream = iter(rows)
    plan = list(screen())
    records, first, kept = collect(plan, lambda *args: next(stream))
    assert next(stream, None) is None
    counts = {'restore': 24, 'window': 30}
    data = table(kept)
    complete = len(kept) == len(plan)
    if complete:
        assert all(v['n'] == counts[kind] for kind, cases in data.items()
                   for case in cases.values() for v in case['builds'].values())
    return dict(first=table(first), qualified=data, complete=complete, blocks=records,
                sessions=sum('data' in row for row in rows),
                timed=sum(len(samples(row)) for row in rows if 'data' in row),
                accepted=sum(len(samples(r)) for pair in kept.values() for r in pair))


def run(out, base):
    decision()
    check(memory(), 'memory')
    check(profiles(), 'profiles')
    measure = driver.measure
    measure.ARMS, measure.REVS, measure.RAW = ARMS, REVS, RAW
    measure.check, measure.read, measure.verify_workers, measure.campaigns = check, read, workers, campaigns
    urls, files = measure.verify(out, base, 18900)
    # No browser, turn, or price evaluation while waiting for the host.
    # Require a full minute of quiet *before* starting the diagnostic.
    sample = driver.sampler()
    streak = 0
    print('Waiting for quiet host', flush=True)
    while streak < 3:
        start = sample()
        time.sleep(20)
        pre = dict(start=start, end=sample())
        streak = streak+1 if ready(pre) else 0
    with LOG.open('x') as stream:
        collect(screen(), driver.trial(stream, urls, files))
    result = verify()
    (HERE/'postdecision.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Diagnostic pairs', sum(b['accepted'] is not None for b in result['blocks']), flush=True)


if __name__=='__main__':
    if len(sys.argv)==1:
        check(verify(), 'postdecision')
        print('Verified post-decision checksums, order and telemetry.')
    else:
        run(*map(Path,sys.argv[1:]))
