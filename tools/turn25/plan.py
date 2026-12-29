"""Freeze targets by the abs(yaw) strict upper limit before arranging reference sheets."""
from pathlib import Path
import json
d=Path('docs/verification/turn25')
source=json.loads((d/'before.json').read_text())
targets={p:r for p,r in source.items() if abs(r[1])>25}
rows={}
def sheets(label,items,n):
    for offset in range(0,len(items),n*n):
        ids=items[offset:offset+n*n]
        rows[f'{label}{offset//(n*n)+1:02}']=dict(n=n,ids=ids)
def match(k):
    return [p for p,r in targets.items() if r[0]==k]
def sort(p):
    k,x,y,h,size,m=targets[p]
    return (y<10, k, p)
sheets('a',sorted(match('local'),key=sort),6)
sheets('k',match('kin'),3)
people=[p for p,v in targets.items() if v[0] not in ('kin','local')]
royal=[p for p in people if p.endswith(('0945.webp','0578.webp')) or '/imperial/' in p]
people=sorted(set(people)-set(royal),key=lambda p:(targets[p][4],p))
sheets('b',people[:216],6)
sheets('c',people[216:264],4)
sheets('d',people[264:309],3)
sheets('e',people[309:],2)
sheets('r',royal,1)
assert len(set(p for r in rows.values() for p in r['ids']))==len(targets)==584
(d/'sheets.json').write_text(json.dumps(rows,indent=2)+'\n')
print([(k,len(v['ids']),targets[v['ids'][-1]][4]) for k,v in rows.items()])
# The independent pitch review extends the same frozen list without repeating faces.
targets={p:r for p,r in source.items() if p not in targets and not -10<r[2]<=16}
assert len(targets)==220
rows={}
civ=match('local')+match('court/people')+match('kin')
sheets('f',civ[:72],6)
sheets('g',civ[72:],3)
formal=['game'+r['path'] for r in json.load(open('docs/verification/map-564/portraits.json')) if 'game'+r['path'] in targets]
mil=sorted(set(targets)-set(civ)-set(formal),key=lambda p:(targets[p][4],p))
sheets('h',mil[:72],6)
sheets('i',mil[72:97],5)
sheets('j',mil[97:133],3)
sheets('l',mil[133:],2)
sheets('m',formal,1)
assert len(set(p for r in rows.values() for p in r['ids']))==len(targets)
(d/'pitch.json').write_text(json.dumps(rows,indent=2)+'\n')
print([(k,len(v['ids']),targets[v['ids'][-1]][4]) for k,v in rows.items()])
