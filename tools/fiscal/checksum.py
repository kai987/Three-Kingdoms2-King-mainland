"""Inventory the actual raw inputs, simulation code, controls and published reports."""
from hashlib import sha256
from pathlib import Path
from report import DOC, SPEC, KEYS, STAGE, compare

paths = {Path(x) for x in (SPEC['input'], SPEC['catalogs'],compare.PLAN['rules'],
         'docs/verification/tax-long/steps.json','tools/tax-long/run.py','tools/tax-long/compare.py',
         'game/build_web.py','game/build_campaigns.py','game/app.js','game/strategy.js',
         'tools/ci/test-groups.json','tests/test_remake_fiscal.py',
         'tests/test_remake_civil_staff.py','tests/test_remake_civil_staff_campaign.py')}
for key in KEYS:
    paths.add(Path('game/data')/('supplements' if key=='279-11' else 'campaigns')/(key+'.json'))
    paths.add(compare.DOC/'raw'/str(STAGE)/(key+'.json.gz'))
for folder,pattern in [(Path('source/remake'),'*.py'),(Path('tools/fiscal'),'*'),(DOC,'*')]:
    paths.update(p for p in folder.rglob(pattern) if p.is_file() and '__pycache__' not in p.parts
                 and not p.name.startswith('.'))
manifest = DOC/'SHA256SUMS'
paths.discard(manifest)
manifest.write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in sorted(paths)))
print('files',len(paths))
