"""Offline recomputation. Run with Python 3.11 or newer, assertions enabled."""
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median
import json

ROOT = Path(__file__).resolve().parent
def elapsed(row):
    return (datetime.fromisoformat(row['completed_at'])-datetime.fromisoformat(row['started_at'])).total_seconds()


def inspect(arm,sha,rid, *, integration=False):
    def read(name):
        return json.loads((ROOT / rid / (name+'.json')).read_text())
    run, summary, plan = read('jobs'), read('browser'), read('plan')
    assert str(run['id']) == rid and run['conclusion'] == 'success' and run['run_attempt'] == 1
    assert sha == summary['commit'] == plan['head']
    if integration and arm=='A':
        assert run['event']=='pull_request' and run['merge_sha']==sha
        assert run['tree']=='34f09192cb82e53d9574f06c9b93af4fce21dc79'
    else:
        assert run['event']=='workflow_dispatch' and run['head_sha']==sha
        assert run['head_branch']=='codex/ci-16-' + ('integration' if integration else ('control' if arm=='A' else 'full-validation'))
    assert plan['full'] and all(plan[k] for k in ('native','rules','soak','web','resupply')) and not plan['publish']
    assert plan['mode']=='full' and not plan.get('pr_reuse') and not plan.get('manual_reuse')
    cases = Counter((r['project'], r['id'], r['title']) for r in summary['cases'])
    assert len(cases)==summary['executions']==172 and set(cases.values())=={1}
    assert all([a['status'] for a in r['attempts']]==['passed'] for r in summary['cases'])
    assert len(summary['shards'])==10
    for device in ('desktop-chromium','touch-chromium'):
        assert len({r['id'] for r in summary['cases'] if r['project']==device})==86
    workers = sorted((row['project'],row['shard'],row['workers']) for row in summary['shards'])
    assert workers == sorted((device,i,1 if i==5 else 2) for device in ('desktop-chromium','touch-chromium') for i in range(1,6))
    inventories, counts = {}, {}
    ids,skipped={},read('skips')
    extra={'test_remake_ci_shards.CampaignCiShardTests.test_only_timed_campaign_workers_apply_game_process_settings'}
    replay=read('soak')
    assert replay['execution_count']==8 and not replay['failures']
    assert len(replay['cases'])==6 and all(c['parity'] for c in replay['cases'])
    for backend in ('python','rust'):
        ids[backend]=Counter(t for shard in range(1,7)
                             for t in (ROOT/rid/f'{backend}-{shard}-cases.txt').read_text().splitlines())
        assert set(ids[backend].values())=={1}
        assert all(ids[backend][case]==int(arm=='B') for case in extra)
    assert ids['python']==ids['rust']
    skipped={k:sorted(v) for k,v in skipped.items()}
    assert len(skipped)==12 and sum(map(len,skipped.values()))==12
    for group,cases_skipped in skipped.items():
        assert group.startswith('python-') or not cases_skipped
        assert set(cases_skipped)<=set(ids['rust'])
    skipped=sorted(case for shard in skipped.values() for case in shard)
    retained=sorted(set(ids['python'])-extra)
    for backend in ('python','rust'):
        names = []
        count = 0
        for index in range(1,7):
            row = read(f'{backend}-{index}')
            assert (row['backend'],row['shard']) == (backend,index) and row['passed']
            assert len(row['workers']) == 2 and all(w['passed'] for w in row['workers'])
            assert sorted(row['files']) == sorted(row['module_ms']) == sorted(
                f for w in row['workers'] for f in w['files'])
            names += [(f,row['registry_sha256']) for f in row['files']]
            count += sum(w['cases'] for w in row['workers'])
        assert len(names) == len(set(names)) == 274
        inventories[backend] = sorted(names)
        counts[backend] = count
        assert count == len(ids[backend]) == (3270 if integration else 3262) + len(extra)*int(arm=="B")
    assert inventories['python']==inventories['rust']
    checks=Counter((j['name'],j['conclusion']) for j in run['jobs'])
    assert checks['verify / gate','success']==1
    assert all(j['conclusion'] in ('success','skipped') for j in run['jobs'])
    active = [j for j in run['jobs'] if j['conclusion']=='success']
    browsers = [j for j in active if ' / browser-ui (' in j['name']]
    rules = [j for j in active if ' / campaign-rules (' in j['name']]
    assert len(active)==38 and len(browsers)==10 and len(rules)==12
    def steps(group,prefix):
        return sum(elapsed(step) for job in group for step in job['steps']
                   if step['name'].startswith(prefix) and step['conclusion']=='success')
    start=datetime.fromisoformat(run['created_at'])
    def finish(group):
        return (max(datetime.fromisoformat(j['completed_at']) for j in group)-start).total_seconds()
    soak = [j for j in active if ' / campaign-soak-' in j['name']]
    supply = [j for j in active if j['name']=='verify / resupply-ui']
    stats = dict(soak_runner=sum(map(elapsed,soak)),resupply_checkout=steps(supply,'Run actions/checkout@'),
                 elapsed=(datetime.fromisoformat(run['updated_at'])-start).total_seconds(),
                 runner=sum(map(elapsed,active)), browser=sum(map(elapsed,browsers)),
                 campaign=sum(map(elapsed,rules)), browser_steps=steps(browsers,'Show the selected scope'),
                 campaign_steps=steps(rules,'Campaign behavior'), checkouts=steps(active,'Run actions/checkout@'),
                 downloads=steps(active,'Run actions/download-artifact@'),
                 web_build_finish=finish([j for j in active if j['name']=='verify / web-build']),
                 campaign_checkout=steps(rules,'Run actions/checkout@'),
                 browser_finish=finish(browsers), campaign_finish=finish(rules))
    return dict(arm=arm,commit=sha,tree=run['tree'],run=rid,seconds=stats,tests=counts), (checks,cases,workers,inventories,retained,skipped,replay)


def main():
    assert __debug__
    sequence = [line.split() for line in (ROOT/'series.tsv').read_text().splitlines()]
    assert ''.join(s[0] for s in sequence)=='ABBAAB' and len(set(s[2] for s in sequence))==6
    results, inventories = zip(*(inspect(*item) for item in sequence))
    labels=('checks','browser','workers','inventory','original cases','declared skips','soak digests')
    for i,current in enumerate(inventories):
        for label,a1,b1 in zip(labels,inventories[0],current,strict=True):
            assert a1==b1,(sequence[i],label)
    for i,j in [(0,1),(2,3),(4,5)]:
        assert {sequence[i][0],sequence[j][0]}=={'A','B'}
    def arm(label):
        subset = [r for r in results if r['arm']==label]
        assert len({(r['commit'],r['tree']) for r in subset}) == 1
        assert all(r['tests']==subset[0]['tests'] for r in subset)
        return subset
    a,b=arm('A'),arm('B')
    assert a[0]['commit']=='e85f0c48bfe41cba012987cf220665e9bd1dc4bf' and a[0]['tree']!=b[0]['tree']
    assert b[0]['commit']=='0dddb47a59ce8532343bb32ba5b2ce74e6627c76'
    assert all(b[0]['tests'][backend]==v+1 for backend,v in a[0]['tests'].items())
    assert all(r['commit'] == sequence[i][1] for i, r in enumerate(results))
    windows = [json.loads((ROOT/r['run']/'jobs.json').read_text()) for r in results]
    assert all(x['updated_at'] <= y['created_at'] for x,y in zip(windows, windows[1:]))
    comparison={}
    for key in a[0]['seconds']:
        left,right=([r['seconds'][key] for r in arm] for arm in (a,b))
        old,new=median(left),median(right)
        comparison[key]=dict(control=old,candidate=new,change_pct=round(100*(new-old)/old,2),
                             paired_seconds=[y-x for x,y in zip(left,right)])
    meets_gate=all(comparison[k]['candidate']<=0.95*comparison[k]['control'] for k in ('elapsed','runner'))
    totals={k:sum(r['seconds']['runner'] for r in group) for k,group in [('A',a),('B',b)]}
    print(json.dumps(dict(runs=results,medians=comparison,paired_coverage=True,passes=meets_gate,
                          matched_runner_seconds=totals), indent=2))


if __name__=='__main__':
    main()
