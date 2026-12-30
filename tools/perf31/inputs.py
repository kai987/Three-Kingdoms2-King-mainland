"""Pin the audited baseline. Separate historical script changes from GIS changes."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

out = Path(sys.argv[1])
root = Path('docs/verification/perf31')
plan = json.loads((root/'plan.json').read_text())
base = plan['baseline']
expected = {f'game/map-{suffix}.js' for suffix in ('commerce','disasters','grain','landscape','military','rim')}
history = {}
selected = set()
for name in ('inputs', 'derived'):
    checkpoint = root.parent/'border-75'/(name+'.sha256')
    rows = checkpoint.read_text().splitlines()
    assert len(rows) == (892 if name=='inputs' else 67)
    for row in rows:
        old, path = row.split(None,1)
        actual = sha256(Path(path).read_bytes()).hexdigest()
        if actual != old:
            if path in {'game/map-canvas.js', 'game/map-navigation.js'}:
                assert old == sha256(subprocess.check_output(['git','show',base+':'+path])).hexdigest()
                selected.add(path)
                continue
            assert path in expected and name == 'inputs'
            assert actual == sha256(subprocess.check_output(['git','show',base+':'+path])).hexdigest()
            history[path] = dict(border75=old,baseline=actual)
        selected.add(path)
assert history.keys()==expected
options = json.loads(Path(plan['optionsFrom']).read_text())
selected.update((plan['scenarioList'],plan['optionsFrom'],options['rules'],options['options'],
                 'tools/population-balance/panel.py','tools/population-balance/report.py',
                 'tools/population-balance/run.py','tools/civic/report.py','tools/winter-supply/speed.py',
                 'docs/verification/civic/plan.json','docs/verification/civic/relief.json',
                 'docs/verification/population-balance/extended.json',
                 'tools/oil-ui/verify.cjs','tools/council-25/maps.cjs','tools/map-545/check.sh'))
for case in Path(plan['scenarioList']).read_text().splitlines():
    selected.add('game/data/'+('supplements' if case=='279-11' else 'campaigns')+'/'+case+'.json')
selected.update(subprocess.check_output(
    ['git','ls-files','source/remake','crates/march-core','game/data','game/config'],text=True).splitlines())
out.mkdir(parents=True,exist_ok=True)
(out/'map-baseline.json').write_text(json.dumps(history,indent=2,sort_keys=True)+'\n')
with (out/'inputs.sha256').open('w') as fp:
    for path in sorted(selected):
        fp.write(sha256(Path(path).read_bytes()).hexdigest()+'  '+path+'\n')
