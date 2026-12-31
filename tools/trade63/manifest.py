"""Hash the measured scenario inputs, implementation, checks and original receipts."""
from hashlib import sha256
from pathlib import Path
from run import PLAN, D

sources = set()
for folder in (D,Path('tools/trade63')):
    sources.update(f for f in folder.rglob('*') if f.is_file()
                   and f.name not in ('SHA256SUMS','.DS_Store') and '__pycache__' not in f.parts)
sources.update(Path(PLAN[key]) for key in ('options','cases'))
for case in Path(PLAN['cases']).read_text().splitlines():
    folder = 'supplements' if case == '279-11' else 'campaigns'
    sources.add(Path('game/data')/folder/(case+'.json'))
sources.update(Path('game')/f for f in ['app.js','map-commerce.js','strategy.js','build_web.py'])
sources.update(Path('source/remake')/(name+'.py') for name in (
    'industry','merchandise','industry_ai','food','food_trade','city_revenue','civilian_market',
    'campaign','households','grain_flow','workforce'))
sources.update(Path('tests')/name for name in (
    'test_remake_city_revenue.py','test_remake_family_changes.py','test_remake_map_topics.cjs'))
(D/'SHA256SUMS').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in sorted(sources)))
