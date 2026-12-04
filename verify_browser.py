from pathlib import Path
import json,statistics,math
d=Path('build/forecast-study')
runs={k:list(map(json.loads,(d/(k+'.jsonl')).read_text().splitlines()))for k in ('A1','B1','B2','A2')}
assert all(len(rs)==2 for rs in runs.values())
result={}
for i,chapter in enumerate(('184-02','208-10')):
    row=runs['A1'][i]
    assert all(rs[i][f]==row[f] for rs in runs.values() for f in ('browser','save_sha256','parity_turns','save_checksums','view_checksums'))
    record={f:row[f] for f in ('browser','save_sha256','parity_turns','save_checksums','view_checksums')}
    for arm,label in [('A','python'),('B','rust')]:
        passes=[runs[arm+j][i]['control_ms'] for j in ('1','2')]
        ms=sorted(passes[0]+passes[1])
        record[label]=dict(control_ms=passes,p50=statistics.median(ms),p95=ms[math.ceil(.95*len(ms))-1])
    record['median_delta_percent']=100*(record['rust']['p50']/record['python']['p50']-1)
    result[chapter]=record
print(json.dumps(result,indent=2))
