"""Check a new full timing bundle against the original, keeping both inventories."""
from pathlib import Path
import sys
import gzip
import json


def load(path, shards):
    data = json.loads(gzip.decompress(path.read_bytes()))
    run = data['workflow']
    assert run['conclusion'] == 'success'
    assert any(j['job']=='verify / gate' and j['conclusion']=='success' for j in run['jobs'])
    assert data['browser']['commit'] == run['sha']
    assert len(data['browser']['shards']) == 2*shards
    profiles = {}
    for backend in ('python', 'rust'):
        groups = data['campaign'][backend]
        assert [g['shard'] for g in groups] == list(range(1,7))
        for g in groups:
            assert g['passed'] and sorted(g['files']) == sorted(g['module_ms'])
            if shards == 4:
                assert len(g['workers']) == 2 and all(w['passed'] and w['cases'] > 0 for w in g['workers'])
                assert sorted(g['files']) == sorted(f for w in g['workers'] for f in w['files'])
        rows = [f for g in groups for f in g['files']]
        assert len(rows) == len(set(rows)) == 214
        profiles[backend] = sorted(rows)
    for device in ('desktop-chromium','touch-chromium'):
        rows = [r for r in data['browser']['cases'] if r['project']==device]
        assert {r['shard'] for r in rows} == set(range(1,shards+1))
        assert len(rows) == len({r['id'] for r in rows}) == 84
        assert all(r['attempts'][-1]['status']=='passed' for r in rows)
        profiles[device] = sorted((r['id'],r['title']) for r in rows)
    print(data['run_id'], run['sha'], run['last_gate_prerequisite'])
    return run, profiles


old, inventory = load(Path(__file__).with_name('50649189043.json.gz'), 3)
new, actual = load(Path(sys.argv[1]), 4)
assert inventory == actual
for metric in ('workflow_elapsed','successful_job_seconds'):
    a,b = old[metric],new[metric]
    print(metric, a,b,f'{100*(1-b/a):.2f}% shorter')
for group in ('campaign-rules','browser-ui','campaign-soak-replay'):
    for run in (old,new):
        jobs = [j for j in run['jobs'] if j['group']==group]
        print(group, len(jobs), 'jobs, longest seconds', max(j['elapsed'] for j in jobs),
              'last finish from start',max(j['start_after_workflow']+j['elapsed'] for j in jobs))
print('speed target', new['workflow_elapsed'] <= old['workflow_elapsed']*.85)
print('job budget', new['successful_job_seconds'] <= old['successful_job_seconds']*1.1)
