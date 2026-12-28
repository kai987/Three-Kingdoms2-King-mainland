"""Check the final encodes, before publication. Read-only image operations."""
from pathlib import Path
import collections
import json

import cv2
import numpy as np
from fit import alignment, b, boxes, cache, features, fresh, match, new, ok, scan, zone
groups=json.loads((Path(__file__).parent/'roster.json').read_text())
order=json.loads(Path('tools/art31/full.json').read_text())
active=set(sum([sum(v,[]) for v in groups.values()],[]))
active.update(x for keys in order.values() for x in keys if x.startswith('kin-'))
available=collections.defaultdict(list)
for sheet,ids in order.items():
    for i,k in enumerate(ids):
        src=f'{sheet}_{i}'
        if k in active and src in boxes:
            if sheet=='full30' and ok(new[src]) and zone(new[src]) in (0,2):
                available[k].insert(0,src)
            else:
                available[k].append(src)
if 'ito' in new:available['local-ito-2'].insert(0,'ito')
if 'ito2' in new:available['local-ito-2'].insert(0,'ito2')
fail=collections.Counter()
def accept(k):
    if not ok(new[k]):return 'angle'
    v=cv2.imread(str(fresh(k)),0)
    if (v[:3,32:-32]<130).sum()>4:return 'top'
    pose=alignment.aligned(scan.known[new[k][2]])
    if pose[10]>.952 or pose[10]<.54:return 'chin'
    return ''
chosen={}
for ident,choices in available.items():
    for k in choices:
        reason=accept(k)
        if not reason:
            tighter=k+'_tight'
            if tighter in new and not accept(tighter):
                k=tighter
            chosen[ident]=k
            break
    else:fail[reason]+=1
for culture,pair in groups.items():
    ids=[i for i in sum(pair,[]) if i in chosen]
    while True:
        bad=match([chosen[i] for i in ids])
        if not bad:break
        _,k,score=max(bad,key=lambda item:item[2])
        ident=next(i for i in ids if chosen[i]==k)
        ids.remove(ident)
        del chosen[ident]
        fail['similar']+=1
np.savez(cache,**features)
missing=[i for i in available if i not in chosen]
print('chosen',len(chosen),'remaining sheets',len(active)-len(available),'reject',fail)
print('daily',[(k,v[:2]) for k,v in new.items() if k.startswith('daily-') and not ok(v)])
home=[k for k,v in new.items() if k.startswith('home') and ok(v)]
print('domestic',len(home),match(home)[:12])
(b/'reject.txt').write_text(' '.join(missing))
(b/'chosen.json').write_text(json.dumps(chosen))
