"""Check the saved paired runs. Times cover 24 animation callbacks, without readbacks."""
import json
from pathlib import Path
from statistics import median
samples=[json.loads(line) for line in Path(__file__).with_name('pairs.jsonl').read_text().splitlines()]
assert len(samples)==10
def summarize(group):
    return {key:median(s[key] for s in group) for key in ('ms','readMs')}
for i in range(5):
    pair=samples[2*i:2*i+2]
    assert all(s['round']==i for s in pair)
    old,new=pair[::-1] if i%2 else pair
    assert old['mode']=='base' and new['mode']=='work'
    assert all(old[key]==new[key] for key in ('coords','checks','navy'))
    a,b=old['counts'],new['counts']
    assert b['validMovement']==b['snapshot']==new['images']==0
    assert b['stamps']<=.75*a['stamps'] and b['words']<=.30*a['words']
    assert len(new['coords'])==24 and len(new['checks'])==len(new['navy'])==3
    print('pair',i+1, 'ms', round(old['ms'],3),round(new['ms'],3),'same samples')
before,after=([r for r in samples if r['mode']==mode] for mode in ['base','work'])
for group in (before,after):
    row=group[0]
    assert all(s['counts']==row['counts'] for s in group)
    print(row['mode'],row['counts'],'requests',row['images'],'bytes',row['bytes'],
          'medians',{k:round(v,3) for k,v in summarize(group).items()})
print('callback time change %.1f%%' % (100*(summarize(after)['ms']/summarize(before)['ms']-1)))
