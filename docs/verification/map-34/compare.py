"""Recheck the sites at which tributaries used to touch or overlap."""
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import distance_transform_edt
from geographic_grid import forward


root = Path('build/m34')
report = {}
for phase in ('before','after'):
    data = json.loads((root/f'{phase}.json').read_text())
    lines = np.load(root/f'{phase}-beds.npz')
    # Readable one-record-per-stroke results, including unpaired observations.
    with (root/f'{phase}.jsonl').open('w') as out:
        for group, rows in data.items():
            records = rows.items() if isinstance(rows,dict) else rows
            for row in records:
                out.write(json.dumps([group,*row],separators=(',',':'),ensure_ascii=False)+'\n')
    unmatched = {g:[k for k,v in data[g].items() if not any(int(i) for i in v['basins'])]
                 for g in ('core','margin')}
    assert not any(unmatched.values())
    # Mirror build_extent's sampling from the authoritative regional grid.
    y,x = np.mgrid[:900,:936]
    u,v = np.moveaxis((forward(np.stack((72+(2*x+1)/26,50-(2*y+1)/30),axis=-1))//2).astype(int),-1,0)
    core=(u>=0)&(v>=0)&(u<676)&(v<512)
    def beds(name):
        mask = lines[name]
        wide = np.zeros_like(core)
        wide[core]=mask[v[core],u[core]]
        return mask,wide

    def measure(a,b):
        if not a.any() or not b.any():
            raise ValueError('empty river in sample')
        return dict(shared=int(np.count_nonzero(a&b)),
                    minCells=round(float(distance_transform_edt(~a)[b].min()),3))

    accepted = {}
    for first,second in [('upper','dadu'),('Jinsha#1','nanpan'),('lo','yu'),('beipan','chishui'),
                         ('shule','datong'),('Tumen','yalu'),('zuli','wei_head'),('tao','wei_head'),
                         ("N'Mai",'Nu#1'),('min_head','tuo'),('du','middle'),('du#1','middle'),('du#2','middle')]:
        key = first+' / '+second
        accepted[key]=[measure(a,b) for a,b in zip(beds(first),beds(second))]
    joins = {}
    for first,second in [('dadu','min:qianwei:nanguang'),('nanpan','hongshui'),('chishui','middle'),
                         ('yu','hongshui'),('datong','huangshui'),('qu','ba_qu'),('Hong','lo'),
                         ('daxia','upper'),('qingyi_shu','dadu'),('min_head','min:shujun:qianwei'),
                         ('beipan','hongshui'),('hongshui','pearl:yulin:cangwu'),('liu','hongshui'),
                         ('zuli','upper'),('tao','upper'),('maqu_bai','upper'),('maqu_hei','upper'),
                         ('qu','jialing:dianjiang:bajun'),('min_fujian','1086 613:1104 620')]:
        key = first+' / '+second
        joins[key]=[measure(a,b) for a,b in zip(beds(first),beds(second))]
    report[phase]=dict(strokes={k:len(data[k]) for k in ('core','margin')},unmatched=unmatched,
                       divides=accepted,mouths=joins,
                       gongGan=[measure(a,b) for a,b in zip(beds('gong'),beds('gan_head'))])
print(json.dumps(report,indent=1))
for pair, projections in report['after']['divides'].items():
    assert all(row['minCells']>2**0.5 for row in projections),pair
for pair, projections in report['after']['mouths'].items():
    assert all(row['shared']>0 for row in projections),pair
# A bank-to-bank join at the Gong has no shared pixel after downsampling.
# Require a common side in that grid, and overlapping ink in the regional one.
regional,wide = report['after']['gongGan']
assert regional['shared']>0 and wide['minCells']<=1
assert (root/'before-retrace.json').read_bytes()==(root/'after-retrace.json').read_bytes()
