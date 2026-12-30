"""Write repository-relative checksums from the documented base after staging delivery."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess

root=Path('docs/verification/winter-supply')
target=root/'SHA256SUMS'
plan=json.loads((root/'plan.json').read_text())
base=Path('docs/verification/population-balance')
options=json.loads((base/'plan.json').read_text())
changes=subprocess.check_output(['git','diff','--cached','--name-only','-z',plan['base']])
files={Path(p) for p in changes.decode().split('\0') if p}
files.discard(target)
files.update([base/'plan.json',base/'extended.json',Path(options['options']),Path(options['rules']),
              Path(plan['scenarios']),Path('tools/payroll-defense/test.sh'),Path('tests/test_remake_operations.py')])
files.update(Path('tools/population-balance').glob('*.py'))
files.update(Path('source/remake').glob('*.py'))
for case in Path(plan['scenarios']).read_text().splitlines():
    files.add(Path('game/data')/('supplements' if case=='279-11' else 'campaigns')/(case+'.json'))
    for seed in plan['seeds']:
        for stage in plan['stages']:
            files.add(Path(plan['reuse'])/str(seed)/str(stage)/(case+'.json.gz'))
assert not {f for f in root.rglob('*') if f.is_file() and f!=target and f not in files}
assert len(files)>600 and all('generated_images' not in str(f) for f in files)
target.write_text(''.join(sha256(p.read_bytes()).hexdigest()+'  '+str(p)+'\n' for p in sorted(files)))
print('files hashed',len(files))
