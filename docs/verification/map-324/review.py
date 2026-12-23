"""Compare the final SVG with the previous browser's registered and painted roads."""
import json, math, sys
from pathlib import Path
sys.path.insert(0, 'docs/verification/map-320')
from near import listforks, graph
b=Path('build/m324')
old=Path('build/m323/confirmed')
cases=json.loads((b/'accepted-ramps.json').read_bytes())
assert len(cases)==90
def bridges(board):
    points=[tuple(map(float,s.split('L')[0].split())) for s in board['close'].split('M')[1:]]
    return sum(1205<x<1215 and 430<y<455 for x,y in points)
def read(group,key):
    return json.loads((group/(key+'.json')).read_bytes())
def angle(g,p):
    import itertools
    x,y=p
    directions=[math.degrees(math.atan2(c[1]-y,c[0]-x)) for c,q in g[tuple(p)]]
    assert len(directions)==3
    return round(min(abs((a-b+180)%360-180) for a,b in itertools.combinations(directions,2)),2)
print('開局','琅邪原橋','現橋','兩岸分岔角','宜都橋頭角','烏孫','移動短岔',sep='\t')
for key,events in sorted(cases.items()):
    a=read(old,key)
    z=read(b/sys.argv[1],key)
    for prop in set(a)|set(z):
        if prop not in ('trails','close'):assert a[prop]==z[prop],(key,prop)
    for i,path in enumerate(a['roads']):
        if path in a['arrows']:assert a['trails'][i]==z['trails'][i]
    curves=[r for r in events if r['kind']=='approach']
    named={r['name']:r for r in curves}
    before=after=east=west=far='—'
    if z['projection']=='eqc':
        g=graph(z['trails'])
        before,after=bridges(a),bridges(z)
        assert before in (2,3) and after==1,key
        assert sum(r['name'].startswith('langya-') for r in curves)==2+int(int(key[8:11])>=234)
        east=angle(g,named['langya-east']['pair'][0]['a'])
        west=angle(g,named['langya-west']['pair'][-1]['b'])
        assert max(east,west)<=32
        if 'yidu-north' in named:
            far=angle(g,named['yidu-north']['pair'][0]['a'])
            assert far<=32
    print(key,before,after,f'{east}/{west}',far,int('wusun' in named),sum(r['name']=='fork' for r in curves),sep='\t')
key='mainland208-10-1'
rows=listforks(read(old,key),'trails')
remaining=listforks(read(b/sys.argv[1],key),'trails')
assert len(rows)==11 and len(remaining)==4
assert sum(r[0] for r in remaining)==25.25
assert all(r in rows for r in remaining)
reasons={'mathura':'共用过河桥，沿东岸分流','shujun':'北行与南行含单向限制','wusun':'沿湖岸共用至山口','yidu':'同一桥面，东岸分流','xiangdong':'移到山脚分流','runan':'在两处渡口前分流','qichun':'共用进城前的弯道','linhe':'沿谷地共用南段','nanjun':'桥后分别通往洲地与南岸','hongnong':'短支线接入岸边路口','ruyin':'保留小沛南路的缓弯'}
with (b/'pairs.tsv').open('w') as f:
    print('序號','近城','原長','處理','現長','依據','原座標',sep='\t',file=f)
    for i,row in enumerate(rows,1):
        length,city,gap,p,*_=row
        keep=row in remaining
        if not keep:
            assert any(tuple(r.get('start',[]))==p and r.get('name') in ('wusun','yidu-east','fork') for r in cases[key])
        print(i,city,length,'保留' if keep else '共用',length if keep else 0,reasons[city],' · '.join(map(str,p)),sep='\t',file=f)
