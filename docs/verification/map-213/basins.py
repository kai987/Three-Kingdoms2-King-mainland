"""Check named outlets, downstream topology, mistaken basin joins and shoreline transects."""
import base64
import json
from pathlib import Path
import subprocess

from build_atlas_water import BENDS, W, H, river_lines, waterways

base = '1088499ad715d6de39e6020ad443bd4002d2906d'
file = 'game/map-relief.js'


def grid(raw):
    spec = json.loads(raw.split('=', 1)[1].strip(' ;\n'))
    cells = bytes(v>>6 for v in base64.b64decode(spec['runs']) for _ in range((v&63)+1))
    assert len(cells) == W*H
    return cells


def idx(point):
    x, y = point
    return y//2*W+x//2


def bank(cells, y):
    return max(x for x in range(1030, 1198, 2) if cells[idx((x, y))])


old = grid(subprocess.check_output(['git','show',base+':'+file]).decode())
new = grid(Path(file).read_text())
sea = {i for i,c in enumerate(new) if not c}
named, branches, lakes = waterways(sea)
assert set.union(*named.values())-sea == {i for i,c in enumerate(new) if c == 3}
b = json.loads(BENDS.read_bytes())
reaches = dict(zip(b['reaches'], river_lines().values(), strict=True))
reaches.update(b['unserved'])
reaches['estuary'] = b['display']['estuary']
reaches.update({k:v for k,v in b['display'].items() if k in reaches})
starts = {tuple(p[0]):k for k,p in reaches.items()}
assert len(starts) == len(reaches)
mouths = {'yellow:wei-jin-mouth', 'estuary', 'huai:old-mouth', 'pearl:cangwu:nanhai'}
chains = {}
for origin in reaches:
    key, seen = origin, []
    while key not in mouths:
        assert key not in seen, origin
        seen.append(key)
        key = starts[tuple(reaches[key][-1])]
    assert idx(reaches[key][-1]) in sea, key
    chains[origin] = key
assert set(chains.values()) == mouths
for origin, out in [('wei:fufeng:jingzhao','yellow:wei-jin-mouth'), ('han:upper','estuary'),
                    ('min:shujun:qianwei','estuary'), ('wo:qiao:huai','huai:old-mouth')]:
    assert chains[origin] == out
roots = {k.split(':')[0]:v for k,v in chains.items()}
outlets = {}
for origin in branches:
    key, seen = origin, []
    while key in branches:
        assert key not in seen, origin
        seen.append(key)
        key = branches[key][1]
    assert key in roots or key in lakes or key in ('sea','edge','south_edge'), key
    outlets[origin] = roots.get(key,key)
for a,bad in [('datong','shule'),('dan','yi_luo'),('maqu_hei','dadu'),
              ('qingjiang','lishui'),('yellow','huai'),('huangshui','wei'),
              ('huai','yangtze'),('jinsha','mekong_upper'),('min','jialing')]:
    assert named[a].isdisjoint(named[bad]), (a,bad)
# Check the turning points, not a monotonic eastward slope across meanders.
bend = reaches['yellow:great-bend']
assert bend[0][1] > min(y for x,y in bend) and bend[-1][1] > 300
assert max(x for x,y in bend) > bend[-1][0] and bend[-1] == [639,326]
assert reaches['estuary'][0] == reaches['yangtze:guangling:wujun'][-1]
assert reaches['huai:old-mouth'][-1][1]+40 < reaches['estuary'][-1][1]
shores = {}
for y in (328,344,360,374,386,396,406,420,430):
    x0, x1 = bank(old,y), bank(new,y)
    assert x0 > x1, (y,x0,x1)
    shores[y] = dict(old=x0, current=x1, retreat=x0-x1)
changed = [p for p in range(W*H) if bool(old[p]) != bool(new[p])]
assert all(1048<=p%W*2<1198 and 314<=p//W*2<442 for p in changed)
print(json.dumps(dict(registered=len(reaches)-1, branches=len(branches), lakes=len(lakes),
                      coast=shores, ocean_gain=len(sea)-old.count(0), changed_mask=len(changed),
                      downstream=chains, tributary_outlets=outlets), indent=2))
