"""Compare shipped JS pigments on identical opening meshes, including map opacity."""
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace
from remake.map_presentation import color_distance, faction_colors

prior = Path(sys.argv[1]).resolve()
assert subprocess.check_output(['git','-C',prior,'rev-parse','HEAD'], text=True).strip() == '293a116268dd2a8e553ecd1bf9f93ef70b1d80e1'
palettes = {}
index = json.loads(Path('game/data/campaigns/index.json').read_text())
for filename in index['catalogs']:
    path = Path('game/data')/filename
    assert path.read_bytes() == (prior / path).read_bytes()
    rows = json.loads(path.read_text())['factions']
    palettes[path.stem] = faction_colors(SimpleNamespace(factions={r['id']: r for r in rows}))
assert len(palettes) == 29
out = Path('build/m224')
def measure(root, label):
    source = (root/'game/style.css').read_text()
    alpha = float(re.search(r'\.realm-tints\s*\{opacity:([\d.]+)',source)[1])
    assert alpha == .46
    def blend(c, ground):
        if not ground: return c
        return '#' + ''.join('%02x' % int(int(c[i:i+2],16)*alpha + int(ground[i:i+2],16)*(1-alpha) + .5) for i in (1,3,5))
    run = subprocess.run(['node', Path(__file__).with_name('pairs.cjs'),root], check=True, text=True,
                         input=json.dumps(palettes), stdout=subprocess.PIPE)
    rows = json.loads(run.stdout)
    (out/(label+'.json')).write_text(json.dumps(rows,indent=1)+'\n')
    seen = {}
    cases = {'all':[], 'adjacent':[]}
    for name,row in rows.items():
        colors = row['colors']
        assert colors['neutral'] == '#c3b9a0'
        for ident, swatch in colors.items():
            assert seen.setdefault(ident,swatch) == swatch
        for a,b in combinations(sorted(colors.keys()-{'neutral'}),2):
            raw, *tints = (color_distance(blend(colors[a],bg),blend(colors[b],bg))
                           for bg in (None,'#637439','#967e47','#b5a66e'))
            pair = (raw,min(tints),name,a,b)
            cases['all'].append(pair)
            if a+','+b in row['borders']: cases['adjacent'].append(pair)
    print(label, 'openings',len(rows),'factions',len(seen)-1)
    for key, values in cases.items():
        print(key,len(values),'flag min', min(values),'mixed min', min(values,key=lambda p:p[1]),
              'pairs below 0.10 / 0.14',sum(v[0]<.10 for v in values),sum(v[0]<.14 for v in values))
        if label=='candidate':
            limits = (.14,.05) if key=='all' else (.19,.07)
            assert all(v[0]>=limits[0] and v[1]>=limits[1] for v in values)
    assert len(cases['all']) == 2855 and len(cases['adjacent']) == 551
    assert [seen[i] for i in ('wei','shu','wu')] == ['#2467ac','#318345','#c44632']
    return {name:r['borders'] for name,r in rows.items()}

assert measure(prior,'baseline') == measure(Path.cwd(),'candidate')
