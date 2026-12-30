"""Reduce paired observations without dropping islands or repeatedly reweighting one seat."""
import csv
import json
from collections import defaultdict, Counter
from pathlib import Path
from statistics import median

root=Path('build/m316')
series=defaultdict(list)
with (root/'results.tsv').open() as src:
    for row in csv.DictReader(src,delimiter='\t'):
        series[row['id']].append(row)
with (root/'places.tsv').open() as src:
    names={r['ID']:r['區域名稱'] for r in csv.DictReader(src,delimiter='\t')}
assert names.keys()-series.keys()=={'luzon'}
assert not series.keys()-names.keys()
flags=Counter()
grades=Counter()
for path in sorted((root/'current').glob('*.json')):
    current=json.loads(path.read_bytes())['markers']
    before=json.loads((root/'before'/path.name).read_bytes())['markers']
    assert before.keys()==current.keys()
    for city,a in current.items():
        b=before[city]
        assert a['tier']==b['tier']
        grades[a['tier']]+=1
        for zoom in ['local','regional','atlas']:
            w,f=a[zoom]
            w0,f0=b[zoom]
            assert w<=w0*.8 and f/w>f0/w0,(path,city,zoom)
            if f<f0:
                flags[(zoom,city)]+=1
print('Sampled walls',dict(grades),'smaller absolute flags',dict(flags))
print('No built walls',sorted(names.keys()-series.keys()))
with (root/'audit.tsv').open('w') as out:
    print('ID','名稱','樣本','原最大%','僅縮圖最大%','新最大%','新最大所屬開局之一','208全域原%','208全域新%','最小城寬比','軍旗高度比中位數',sep='\t',file=out)
    for city,rows in sorted(series.items()):
        target=next((r for r in rows if r['opening']=='mainland208-10-1'),{})
        def ratios(key):
            return [float(r['current_'+key])/float(r['before_'+key]) for r in rows]
        highest=max(rows,key=lambda r:float(r['current_wall']))
        peaks=[max(float(r[stage+'_wall']) for r in rows) for stage in ['before','scaled','current']]
        print(city,names[city],len(rows),*peaks,highest['opening'],target.get('before_wall','—'),
              target.get('current_wall','—'),round(min(ratios('wallScale')),4),
              round(median(ratios('flagScale')),4),sep='\t',file=out)
