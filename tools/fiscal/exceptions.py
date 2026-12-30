"""Break down deteriorating arrears cases without selecting away lost realms."""
import sys
from collections import Counter
from pathlib import Path
from report import END,KEYS,SEEDS,read,write


def period(base,trial,start,stop):
    books = []
    for doc in (base,trial):
        arrears = Counter()
        city_turns = Counter()
        for _,_,_,owners in doc['rows'][start:stop+1]:
            for k,r in owners.items():
                city_turns[k] += r[0]
                arrears[k] += r[5]
        books.append((city_turns,arrears))
    cities = [a.total() for a,b in books]
    unpaid = [b.total() for a,b in books]
    sides = books[0][0].keys() | books[1][0].keys()
    # Each contribution uses its own world's denominator. Disappearing
    # realms keep their observed frames only. All contributions sum to delta.
    diff = {k:100*(books[1][1][k]/cities[1]-books[0][1][k]/cities[0]) for k in sides}
    rates = [100*count/size for count,size in zip(unpaid,cities)]
    delta = rates[1]-rates[0]
    assert abs(sum(diff.values())-delta)<1e-8
    def row(key):
        return dict(owner=key,change=diff[key],arrears=[q[key] for p,q in books],
                    cityTurns=[p[key] for p,q in books])
    ranked = sorted(sides,key=lambda k:(-diff[k],k))
    return dict(start=start,stop=stop,cities=cities,arrears=unpaid,rates=rates,delta=delta,
                increases=[row(k) for k in ranked[:3] if diff[k]>0],
                decreases=[row(k) for k in reversed(ranked[-3:]) if diff[k]<0])


def explain(root,key,seed):
    a,b = (read(root,arm,seed,key) for arm in ('baseline','candidate'))
    report = period(a,b,1,END)
    report['years'] = [period(a,b,start,start+35) for start in range(1,END,36)]
    return report


if __name__=='__main__':
    import json
    root,folder = map(Path,sys.argv[1:3])
    docs = json.loads((folder/'cases.json').read_text())['full']
    result = {f"{c['seed']}/{c['key']}":explain(root,c['key'],c['seed']) for c in docs
              if c['violations'].get('arrears')}
    write(folder/'arrears.json',result)
