"""Use project identities and blood ties. Exclude adoption, affinity and sworn brothers."""
from collections import defaultdict
import json,sys
from pathlib import Path
sys.path.insert(0,'source')
from remake import succession
d=Path('docs/verification/art55')
def read(p):return json.loads(p.read_text())
base=read(d.parent/'art37/base.json')
rows=set(succession._family_rows())
parents=defaultdict(set)
related=defaultdict(set)
for kind,a,b in rows:
    if kind in ('parent_child','grandparent'):parents[b].add(a)
    if kind in ('sibling','uncle_nephew','cousin'):related[a].add(b);related[b].add(a)
def ancestors(k):
    result=set()
    todo={k}
    while todo:
        key=todo.pop()
        result.add(key)
        todo.update(parents[key]-result)
    return result
tree={i:ancestors(r['key']) for i,r in base.items()}
links={}
for rank,(_,i,j,*_) in enumerate(read(d/'scan.json')['pairs'],1):
    a,b=tree[str(i)],tree[str(j)]
    shared=a&b
    collateral={(x,y) for x in a for y in b if y in related[x]}
    if shared or collateral:
        links[str(rank)]=[sorted(shared),sorted(collateral)]
        print(rank,base[str(i)]['name'],base[str(j)]['name'], '*' if str(rank) in read(d/'strong.json') else '')
report=dict(records=len(rows),kinds=sorted(set(r[0] for r in rows)),matched=links)
(d/'family.json').write_text(json.dumps(report,indent=1)+'\n')
