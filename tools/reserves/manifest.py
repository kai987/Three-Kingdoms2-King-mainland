"""Hash all evidence, comparison inputs, relevant tests and implementation at this revision."""
from hashlib import sha256
from pathlib import Path
from summarize import DOC, prior, KEYS, SEEDS

paths = {Path(name) for name in ('game/app.js','game/strategy.js','game/build_campaigns.py',
    'game/build_web.py','game/build_march_core.py','crates/march-core/Cargo.toml','crates/march-core/Cargo.lock','tools/ci/test-groups.json','tests/test_remake_reserves.py',
    'tests/test_remake_fiscal.py','tools/tax-long/run.py','tools/tax-long/compare.py',
    'docs/verification/tax-long/steps.json','docs/verification/fiscal/plan.json',
    prior.SPEC['catalogs'],prior.SPEC['input'],prior.compare.PLAN['rules'])}
for key in KEYS:
    paths.add(Path('game/data')/('supplements' if key=='279-11' else 'campaigns')/(key+'.json'))
    for seed in SEEDS:
        for arm in ('baseline','candidate'):
            base=prior.base_path(prior.DOC/'raw',arm,seed)
            paths.add(base/'5'/(key+'.json.gz'))
            if arm=='candidate':
                paths.add(base/'audit'/(key+'.json'))
for directory,pattern in ((DOC,'*'),(Path('tools/reserves'),'*'),(Path('tools/fiscal'),'*'),
                          (Path('source/remake'),'*.py'),(Path('crates/march-core/src'),'*.rs')):
    paths.update(p for p in directory.rglob(pattern) if p.is_file() and '__pycache__' not in p.parts
                 and not p.name.startswith('.'))
manifest=DOC/'SHA256SUMS'
paths.discard(manifest)
manifest.write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in sorted(paths)))
print(len(paths),'files')
