"""Bind stable IDs to the previous build and to the campaign, never to a name alone."""
import json
from pathlib import Path
d=Path('docs/verification/map-520')
old=d.parent/'map-519'
def read(name):
    return json.loads(Path(name).read_text())
def rows(name):
    return list(map(json.loads,(old/(name+'.jsonl')).read_text().splitlines()))
base,selected,sizes=rows('baseline'),rows('selection'),rows('after')
people={p['person_id']:p for p in read('game/data/campaigns/208-10.json')['people']}
women={p['person_id'] for p in read('art/portraits/plan.json')['female_art_direction']['people']}
exceptions={'san14-candidate-0318','historical-goguryeo-queen-u','world-yamatai-chief'}
assert len(women)==52 and not women.intersection(exceptions)
roles=read(d.parent/'map-517/roles.json')
with (d/'baseline.jsonl').open('w') as out:
    for j,(r,s,t) in enumerate(zip(base,selected,sizes,strict=True)):
        assert j==r['num']==s['num']==t['num'] and s['sha']==t['sha']
        x,y,w,flip=s['frame']
        k=r['id']
        a=people.get(k,{})
        group='women' if k in women else 'additional' if k in exceptions else 'generic' if k.startswith('world-') else 'other'
        print(json.dumps(dict(num=j,id=k,name=s['name'],path=r['path'],
                              width=t['side'],zone=s['zone'],flip=s['flip'],
                              crop=[(x-w/2)/1000,(y-w/2)/1000,w/1000],
                              review=group,years=[a.get(f+'_year') for f in ('birth','service','death')],
                              role=[roles[j][t] for t in ('w','i','a')]),ensure_ascii=False),file=out)
