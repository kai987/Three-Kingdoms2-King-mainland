from pathlib import Path
from statistics import mean,median
import json

import sys

root=Path(sys.argv[1])
signatures=set()
for mode in ('touch','desktop'):
    d=json.loads((root/('paired-'+mode+'.json')).read_text())
    assert d['mode']==mode and d['save']=='636d081eae4520dfae70084e419ea99dd41508b27496c78f234daf4d6ddf198b'
    signatures.add(tuple((r['control']['turn'],r['control']['save'],r['control']['view']) for r in d['rows']))
    assert len(d['rows'])==36
    for i,row in enumerate(d['rows']):
        assert row['index']==i
        assert list(row)[1:]==(['control','candidate'] if i%2==0 else ['candidate','control'])
        for key in ('turn','save','view'):
            assert row['control'][key]==row['candidate'][key]
        assert row['control']['turn']==100+i
    columns=[[r[k]['ms'] for r in d['rows']] for k in ('control','candidate')]
    for k,values in zip(('control','candidate'),columns):
        print(mode,k,'mean, median, nearest-rank P95 (ms)',round(mean(values),2),round(median(values),2),round(sorted(values)[34],2))
    print(mode,'decrease %',round(100*(1-mean(columns[1])/mean(columns[0])),2),'faster turns',sum(a>b for a,b in zip(*columns)))
assert len(signatures)==1
print('All 72 pairs agree on saves and full views.')
