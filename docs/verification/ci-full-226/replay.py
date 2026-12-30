"""Replay the largest assigned workload with fixed case times. No runner queue model."""
import json
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2]/'tools/ci'))
import run_campaign_tests as runner
from calibrate_campaign_shards import read, module_times

estimates = json.loads(runner.DURATIONS.read_text())['backends']
groups = json.loads(subprocess.check_output(['node', '-e', """
const {loadBrowserScope}=require('./tools/browser-tests/scope.cjs');
const {partition,PROJECTS}=require('./tools/browser-tests/case-shards.cjs');
const {selectedCases}=loadBrowserScope({planPath:''});
console.log(JSON.stringify(Object.fromEntries(PROJECTS.map(p=>[p,[3,4].map(count=>
 partition(selectedCases,p,{count}).map(bin=>bin.cases.map(c=>c.id)))]))));
"""], cwd=runner.ROOT))
for run in (50642610930, 50649189043):
    data = read(here/f'{run}.json.gz')
    print(run, 'largest assignment in seconds, old / recalibrated / with parallelism')
    for backend in runner.BACKENDS:
        costs = module_times(data, backend)
        weights = estimates[backend]
        old = [s['files'] for s in data['campaign'][backend]]
        new = runner.partition_files(sorted(costs), durations=weights)
        pairs = [w for shard in new for w in runner.partition_modules(shard, 2, durations=weights)]
        def peak(bins):
            assert sorted(f for b in bins for f in b) == sorted(costs)
            return round(max(sum(costs[k] for k in b) for b in bins)/1000,1)
        print(backend, peak(old), peak(new), peak(pairs))
    for project, (three, four) in groups.items():
        rows = [row for row in data['browser']['cases'] if row['project']==project]
        costs = {r['id']:r['duration_ms'] for r in rows}
        old = [[r['id'] for r in rows if r['shard']==s] for s in range(1,4)]
        print(project, peak(old), peak(three), peak(four))
