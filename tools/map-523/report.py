"""Evaluate a hypothetical reuse of the older paintings, without altering the game."""
from collections import Counter
import csv
import json
import numpy as np
from scan import d

people = list(map(json.loads, (d/'people.jsonl').read_text().splitlines()))
reviews = {}
with (d/'notes.tsv').open() as stream:
    for group, key, name, ref, note in list(csv.reader(stream, delimiter='\t'))[1:]:
        i = int(key)
        assert people[i]['name'] == name and i not in reviews
        reviews[i] = dict(group=group, ref=ref, note=note)
groups = Counter(x['group'] for x in reviews.values())
proposed = [i for i,r in reviews.items() if r['group']=='restore']
assert groups['restore']==8 and groups['redraw']==5 and proposed[0]==681
assert all(people[i]['changed'] for i in proposed)
assert all(people[i]['name'] not in ['祝融','赵氏贞'] for i in reviews)

older = np.load(d.parent/'map-521/v520.npy',allow_pickle=False)
current = np.load(d.parent/'map-522/after.npy',allow_pickle=False)
assert older.shape == current.shape == (1224,128)
ids = np.array([r['id'].split('@')[0] for r in people])
mask = np.triu(ids[:,None]!=ids[None,:],1)
limit = .85
def pairs(x):
    return {tuple(map(int,r)) for r in np.argwhere(mask & (x>=limit))}
baseline = pairs(current@current.T)
mixed = current.copy()
mixed[proposed] = older[proposed]
scores = mixed@mixed.T
result = pairs(scores)
assert mask.sum()==748472 and len(baseline)==32
def top(i):
    j=int(np.argmax(np.where(ids!=ids[i],scores[i],-2)))
    return dict(n=i,person=people[i]['name'],other=people[j]['name'],similarity=round(float(scores[i,j]),6))
audit=dict(groups=groups, threshold=limit, comparisons=int(mask.sum()), before=len(baseline),
           simulated=len(result), added=sorted(result-baseline), removed=sorted(baseline-result),
           nearest=[top(i) for i in proposed])
(d/'simulation.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n')
print(audit)
assert not audit['added']
