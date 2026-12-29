"""Compare the legacy draw weights with both the frozen and current game-direction profiles."""
from collections import Counter
import sys
from pick import get,save,d,b
sys.path[:0]=['source','tools/turn25']
from remake import local_portrait_data as data
import scan
scan.known.clear()
zones=['LU','RU','L','F','R']
def zone(x,y):
    if abs(x)<10:return 'F'
    return ('L' if x<0 else 'R')+('U' if y>=10 else '')
def pct(c):
    return [round(100*c[z]/sum(c.values()),5) for z in zones]
def delta(a,c):
    return round(max(abs(x-y) for x,y in zip(pct(a),pct(c))),5)
def main():
    before=get(d.parent/'turn25/officers.json')
    old=Counter(zone(x,y) for _,x,y,h in before.values())
    raw={}
    for i,(p,m) in scan.groups().items():
        x,y,h=scan.score(p,m)
        raw[i]=[zone(x,y),x,y,h]
    assert raw.keys()==before.keys()
    now=Counter(v[0] for v in raw.values())
    save(b/'officers.json',raw)
    table=dict(order=zones,old=old,live=now,oldPct=pct(old),livePct=pct(now))
    base=get(d/'base.json')
    s=get(b/'selection.json')
    out={i:s['trials'][k]['z'] for i,k in s['selected'].items()}
    assert out=={i:t['z'] for i,t in base.items()}
    for sex,weights in enumerate(data.HOME_WEIGHTS):
        for group in ['home','regional','kin']:
            c=Counter()
            if group=='home':
                for n,w in enumerate(weights,8 if sex else 1):c[out[f'clerk-{n:02}']]+=w
            elif group=='regional':
                for key,pools in data.WEIGHTS.items():
                    assert sum(w for _,w in pools[sex])==10000
                    for n,w in pools[sex]:c[out[f'local-{key}-{n}']]+=w
            else:
                c.update(z for i,z in out.items() if i.startswith('kin-') and base[i]['sex']==sex)
            table[group+str(sex)]=dict(pct=pct(c),vsOld=delta(c,old),vsLive=delta(c,now))
            assert delta(c,old)<=1
    print(table)
    save(d/'exposure.json',table)
try:main()
finally:scan.model.detector.close()
