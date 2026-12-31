from pathlib import Path
import json
from statistics import median
folder=Path(__file__).parent
def rows(label):
    for suffix in ('','2','3'):
        data=json.loads((folder/f'{label}{suffix}.json').read_text())
        assert not data['errors'] and len(data['rows'])==12
        yield from data['rows']
mix=list(rows('map'))
zoom=list(rows('gestures'))
out={}
for width in (1440,390):
    def grouped(rows,arms):
        groups=[[r for r in rows if r['arm']==arm] for arm in arms]
        assert all(len(g)==9 for g in groups)
        assert all(r['settled'] and r['end']==groups[0][0]['end'] for g in groups for r in g)
        return groups
    mixed=grouped([r for r in mix if r['width']==width],('base','optimized'))
    gesture=grouped([r for r in zoom if r['mobile']==(width==390)],(0,1))
    def compute(groups,key,fn=lambda x:x):
        vals=[[fn(r[key]) for r in g] for g in groups]
        a,b=map(median, vals)
        return dict(before=a,after=b,reduction=round(100*(1-b/a),3),samples=vals)
    stats=dict(mixedMs=compute(mixed,'taskMs'),frameIntervalP95=compute(mixed,'p95'),fps=compute(mixed,'elapsed',lambda x:36000/x),zoomMs=compute(gesture,'ms'),zoomWrites=compute(gesture,'writes'))
    out[width]=stats
    assert stats['frameIntervalP95']['after']<=stats['frameIntervalP95']['before']+17
    assert stats['zoomWrites']['after']<=stats['zoomWrites']['before']
    for k,v in stats.items():print(width,k,*[round(v[f],3) for f in ['before','after','reduction']])
(folder/'paired.json').write_text(json.dumps(out,indent=2)+'\n')
