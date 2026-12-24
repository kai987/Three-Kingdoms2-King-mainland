"""Bind sheet slots to the 5.17 roster before drawing."""
import json
from pathlib import Path
d=Path('docs/verification/map-518')
old=d.parent/'map-517'
def rows(name):
    return [json.loads(x) for x in (old/(name+'.jsonl')).read_text().splitlines()]
base, selected, sizes=rows('baseline'), rows('selection'), rows('after')
targets={r['num'] for r in selected if r['zone']>=6} | {5}
assert len(targets)==124 and selected[5]['name']=='庞统'
roles=json.loads((old/'roles.json').read_text())
def order(j):
    return (roles[j]['kind']!='front',roles[j]['w']-roles[j]['i'],j)
plan={}
def plate(k,mode,ids,n):
    assert len(ids)==n*n and len(set(ids))==len(ids)
    plan[k]=dict(mode=mode,ids=ids,n=n)
    print(k,mode,' '.join(selected[j]['name'] for j in ids))
plate('a01','front',[4,5,38,39,54,55,51,52,1116],3)
plate('a02','side',[21,49,53,206,211,129,131,176,224,230,66,70,82,83,93,97],4)
used={n for r in plan.values() for n in r['ids']}
rest=sorted(targets-used,key=order)
plate('a03','front',rest[:25],5)
plate('a04','side',rest[25:50],5)
plate('a05','side',rest[50:75],5)
plate('a06','mix',rest[75:]+[969 if 969 not in rest[75:] else 1095],5)
plate('a07','front',[4,5,38,39,54,55,51,52,1116],3)
plate('a08','front',[4,51,52,21,1082,83,49,53,1116],3)
plate('a09','front',[792,797,800,811,864,894,932,961,966,978,1047,1059,1084,1086,1092,1094,1095,969,176,70,66,82,93,97,230],5)
plate('a10','front',[4,51,52,83,797,800,811,1084,932,961,966,1059,1086,1092,1094,1095],4)
plate('a11','front',[83,792,864,1047],2)
assert {n for p in plan.values() for n in p['ids']}==targets
(d/'sheets.json').write_text(json.dumps(plan,indent=1)+'\n')

# Preserve the actual 5.17 display orientation and normalized framing.
with (d/'baseline.jsonl').open('w') as out:
    for j,(r,s,t) in enumerate(zip(base,selected,sizes,strict=True)):
        assert j==r['num']==s['num']==t['num'] and s['sha']==t['sha']
        x,y,w,flip=s['frame']
        print(json.dumps(dict(num=j,id=r['id'],name=s['name'],path=r['path'],
                              width=t['side'],zone=s['zone'],flip=s['flip'],
                              crop=[(x-w/2)/1000,(y-w/2)/1000,w/1000]),ensure_ascii=False),file=out)
