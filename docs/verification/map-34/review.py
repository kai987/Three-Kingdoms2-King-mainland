"""List all contacts where the dominant HydroBASINS main basins differ."""
import json
from pathlib import Path
from collections import Counter
cache = Path('build/m34')
def primary(row):
    ids = row['basins']
    return max((i for i in ids if i!='0'),key=ids.get)

def category(a,b,wide):
    names=set([a,b])
    if wide:
        return 'outer-deltas'
    if names=={'xiang_head','gui'}:
        return 'lingqu'
    if any(k.startswith(('yellow:', 'huai:')) for k in names):
        return 'historical-mainstem'
    if any(':' in k for k in names):
        return 'registered-reach'
    if names & {'si','sui','quanzhou'}:
        return 'historical-channels'
    return 'mouths-and-deltas'

for phase in ('before','after'):
    data=json.loads((cache/(phase+'.json')).read_text())
    counts=Counter()
    with (cache/(phase+'-contacts.jsonl')).open('w') as file:
        for k,pairs in [('core','touch'),('margin','outertouch')]:
            for a,b,n in data[pairs]:
                left,right=[primary(data[k][key]) for key in (a,b)]
                if left==right:
                    continue
                tag=category(a,b,k=='margin') if phase=='after' else 'baseline'
                counts[tag]+=1
                file.write(json.dumps([tag,k,a,b,n,left,right],ensure_ascii=False)+'\n')
    print(phase,counts)
