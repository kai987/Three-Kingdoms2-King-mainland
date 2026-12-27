"""Hash all evidence, comparison inputs, relevant tests and implementation at this revision."""
from hashlib import sha256
from pathlib import Path
from report_security import DOC, prior, prev, flow, KEYS, SEEDS

paths = {Path(name) for name in ('README.md','README.zh-TW.md','game/app.js','game/strategy.js','game/build_campaigns.py',
    'game/build_web.py','game/build_march_core.py','crates/march-core/Cargo.toml','crates/march-core/Cargo.lock','tools/ci/test-groups.json','tests/test_remake_reserves.py',
    'tests/test_remake_fiscal.py','tests/test_remake_grain_flow.py','tests/test_remake_grain_security.py','tools/reserves/summarize.py',
    'docs/verification/reserves/plan.json','tools/tax-long/run.py','tools/tax-long/compare.py',
    'docs/verification/tax-long/steps.json','docs/verification/fiscal/plan.json',
    prior.SPEC['catalogs'],prior.SPEC['input'],prior.compare.PLAN['rules'])}
for key in KEYS:
    paths.add(Path('game/data')/('supplements' if key=='279-11' else 'campaigns')/(key+'.json'))
    for seed in SEEDS:
        paths.add(flow.DOC/'raw/final'/str(seed)/'flow'/(key+'.json'))
        for arm in ('baseline','final'):
            base=prior.base_path((flow.DOC if arm=='final' else prior.DOC)/'raw',arm,seed)
            paths.add(base/'5'/(key+'.json.gz'))
            if arm=='final':
                paths.add(base/'audit'/(key+'.json'))
for directory,pattern in ((DOC,'*'),(Path('tools/grain-flow'),'report_flow.py'),(Path('tools/grain-security'),'*'),(Path('tools/fiscal'),'*'),
                          (Path('source/remake'),'*.py'),(Path('crates/march-core/src'),'*.rs')):
    paths.update(p for p in directory.rglob(pattern) if p.is_file() and '__pycache__' not in p.parts
                 and not p.name.startswith('.'))
for name in Path('tools/grain-security/check.sh').read_text().split():
    if name.startswith('test_remake_'):
        paths.add(Path('tests')/(name+'.py'))
for tag in ('strategy','development_supply_ui','order_confirm','command_books','preview_factions'):
    paths.add(Path('tests')/('test_remake_'+tag+'.cjs'))
paths.update(flow.DOC.glob('workers/*/*.json'))
paths.update(flow.DOC.glob('workers/*/5/*.json.gz'))
paths.add(flow.DOC/'plan.json')
paths.add(prev.DOC/'report/summary.json')
manifest=DOC/'SHA256SUMS'
paths.discard(manifest)
manifest.write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in sorted(paths)))
print(len(paths),'files')
