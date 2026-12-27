import json,sys,statistics,subprocess
from pathlib import Path
d=Path(__file__).resolve().parent
root=next(p for p in d.parents if (p/'tools/ci/run_campaign_tests.py').is_file())
sys.path.insert(0,str(root/'tools/ci'))
import run_campaign_tests as r
runs = [52012035859, 52014815807, 52028056452]
base = '3ed4206ef54522dbb6400c36e742983555fed857'
control=json.loads(subprocess.check_output(['git','show',base+':tools/ci/campaign-durations.json'],cwd=root))
def files(i,b):
    shards=[json.load((d/str(i)/(b+'-'+str(n)+'.json')).open()) for n in range(1,7)]
    assert all(x['passed'] and x['backend']==b and x['shard']==n and sorted(x['files'])==sorted(x['module_ms']) for n,x in enumerate(shards,1))
    values={k:v for x in shards for k,v in x['module_ms'].items()}
    assert len(values)==shards[0]['all_file_count']==sum(len(x['files']) for x in shards)
    return values
data={'schema':control['schema'],'source':{'run_ids':runs,'basis':'Per-backend median across successful runs containing each module in the most recent inventory.'},'backends':{}}
def score(groups,weights,obs):
    return [max(sum(obs[path] for path in part) for part in r.partition_modules(group,2,durations=weights))//1000 for group in groups]
for b in r.BACKENDS:
    old=control['backends'][b]
    history=[files(i,b) for i in runs]
    latest=history[-1]
    fresh={k:round(statistics.median(max(1,x[k]) for x in history if k in x)) for k in sorted(latest)}
    data['backends'][b]=fresh
    groups=r.partition_files(latest,durations=old)
    for name,s in [('old',score(groups,old,latest)),('workers',score(groups,fresh,latest)),('all',score(r.partition_files(latest,durations=fresh),fresh,latest))]:
        print(b,name,s,sum(s),file=sys.stderr)
    print(b,'unmeasured',len(set(latest)-set(old)),file=sys.stderr)
print(json.dumps(data,indent=2))
