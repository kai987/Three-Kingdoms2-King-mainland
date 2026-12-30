"""Record engine changes, scenario data, harness, inherited options and validation evidence."""
from pathlib import Path
from hashlib import sha256
import subprocess
import json
import sys

root = Path('docs/verification/grain33')
plan = json.loads((root/'plan.json').read_text())
prior = json.loads(Path(plan['config']).read_text())
common = json.loads(Path(prior['optionsFrom']).read_text())
files = {Path(name) for name in (plan['config'],prior['optionsFrom'],prior['scenarioList'],
         common['options'],common['rules'],'docs/verification/population-balance/extended.json',
         'tools/perf31/run.py','tools/perf31/check.sh','tools/population-balance/run.py',
         'tools/population-balance/report.py','docs/testing.md','game/build_march_core.py')}
for case in Path(prior['scenarioList']).read_text().splitlines():
    files.add(Path('game/data')/('supplements' if case=='279-11' else 'campaigns')/(case+'.json'))
for name in subprocess.check_output(['git','diff','--name-only',plan['base'],'--','game','source','tests'],
                                    text=True).splitlines():
    files.add(Path(name))
for folder in (root,Path('tools/grain33')):
    files.update(p for p in folder.glob('*') if p.is_file() and p.name!='SHA256SUMS')
for name in sys.argv[1:]:
    files.update(p for p in Path(name).rglob('*') if p.is_file())
for path in sorted(files):
    print(sha256(path.read_bytes()).hexdigest(),'  ',path,sep='')
