"""Reproducible inputs, implementation and raw measurement manifests."""
from hashlib import sha256
from pathlib import Path
from run import PLAN, D

paths = set()
for folder in (D,Path('tools/grain65')):
    paths.update(f for f in folder.rglob('*') if f.is_file()
                 and f.name not in ('SHA256SUMS','.DS_Store') and '__pycache__' not in f.parts)
paths.update(Path(PLAN[key]) for key in ('options','cases'))
for case in Path(PLAN['cases']).read_text().splitlines():
    folder = 'supplements' if case == '279-11' else 'campaigns'
    paths.add(Path('game/data')/folder/(case+'.json'))
for arm in ('control','aid'):
    paths.update((Path(PLAN['old'])/arm).glob('*.json.gz'))
paths.update(Path('game')/f for f in ('app.js','map-commerce.js','strategy.js','build_web.py'))
paths.add(Path('tools/trade63/report.py'))
paths.update(Path('source/remake').rglob('*.py'))
paths.update(Path('tests')/name for name in ('test_remake_grain_caravans.py','test_remake_strategy.cjs'))
(D/'SHA256SUMS').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in sorted(paths)))
