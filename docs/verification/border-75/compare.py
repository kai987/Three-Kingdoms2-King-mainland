"""From the project root, compare the new mesh to the exact slider baseline."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess

here = Path(__file__).parent
plan = json.loads((here/'plan.json').read_text())
old = here.parent/'border-slider'
work = Path('build/border-slider')
baseline = Path('build/border-75/baseline')
previous = baseline/work
previous.mkdir(parents=True, exist_ok=True)
game = baseline/'game'
game.mkdir(exist_ok=True)
for path in Path('game').glob('*.js'):
    dest = game/path.name
    if path.name in ('map-india.js','map-silk-road.js','map-border-curves.js'):
        original = subprocess.check_output(['git','show',plan['base']+':'+str(path)])
        dest.write_bytes(original)
        if path.name != 'map-border-curves.js':
            def data(p):
                pack = json.loads(p.read_text().split('=',1)[1].strip(';\n'))
                del pack['curves']
                return pack
            assert data(path) == data(dest), path
    elif not dest.is_symlink():
        dest.symlink_to(path.resolve())
for name in ('pack.json','openings.json'):
    if not (previous/name).is_symlink():
        (previous/name).symlink_to((work/name).resolve())
subprocess.run(['node',Path('tools/border-slider/compile.cjs').resolve()], cwd=baseline, check=True)
for line in (old/'derived.sha256').read_text().splitlines():
    expected, path = line.split()
    src = baseline/path if (baseline/path).exists() else Path(path)
    assert sha256(src.read_bytes()).hexdigest() == expected, path
for line in (here/'baseline.sha256').read_text().splitlines():
    expected, path = line.split()
    src = work/'level-75.json' if path.endswith('golden.json') else baseline/path
    assert sha256(src.read_bytes()).hexdigest() == expected, path
print('Original slider inputs, full 100% endpoint and frozen 75% controls matched')
before = json.loads((old/'verified.json').read_text())
after = json.loads((work/'verified.json').read_text())
assert len(after) == plan['openings'] * len(plan['projections'])
assert sum(row['cities'] for row in after) == plan['cities']
def content(root, key):
    scene = json.loads((root/'site/dates'/f'{key}.json').read_text())
    for edge in scene['edges']:
        del edge['box']  # Viewport culling bounds follow the new control points.
    return scene
for a,b in zip(before,after,strict=True):
    for k in ('shape','realm'):
        assert a.pop(k) != b.pop(k)
    assert a == b, a['key']
    assert content(previous,a['key']) == content(work,a['key']), a['key']
print(len(after),'maps with updated territory and realm contours, unchanged cities, ownership, selection paths and river ink')
