"""Additional same-junction screen for 208. Count pairs, including triple forks.
Follow the two arms to the next junction at quarter-unit stations. This is
a measure of visual proximity, not proof that the routes can be combined.
"""
import numpy as np, json, re, math,sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path
def graph(paths):
    links=defaultdict(list)
    for d in paths:
        for op,vals in re.findall('([MLQ])([^MLQ]+)',d):
            p=tuple(map(float,vals.split()))
            b=p[-2:]
            if op!='M' and a!=b:
                c=p[:2] if op=='Q' else ((a[0]+b[0])/2,(a[1]+b[1])/2)
                links[a].append((c,b))
                links[b].append((c,a))
            a=b
    return links

def branch(adj,a,first):
    s=[a]
    c,b=first
    visited=set()
    while (a,c,b) not in visited:
        visited.add((a,c,b))
        for t in [.25,.5,.75,1]:s.append(tuple((1-t)**2*x+2*t*(1-t)*y+t*t*z for x,y,z in zip(a,c,b)))
        if len(adj[b])!=2 or b==s[0]:break
        a,(c,b)=b,next((q for q in adj[b] if q!=(c,a)),(c,a))
    return np.array(s)
def line(pp):
    tt=np.r_[0,np.linalg.norm(np.diff(pp,axis=0),axis=1).cumsum()]
    t=np.arange(0,tt[-1],.25)
    return np.stack([np.interp(t,tt,p) for p in pp.T],axis=1)
def listforks(data,key,inspect=False):
    adj=graph(data[key])
    r=[]
    for a,E in adj.items():
        if len(E)<3:continue
        for first,second in combinations(E,2):
            l,rh=branch(adj,a,first),branch(adj,a,second)
            x,y=line(l),line(rh)
            n=min(len(x),len(y))
            if n<16:continue
            diff=np.linalg.norm(x[:n]-y[:n],axis=1)
            t=np.arange(n)/4
            t1=int(np.argmax(np.r_[diff>np.minimum(2.0,.45*t+.25),True]))
            if t1<16: continue
            city=min(data['cities'],key=lambda p:math.dist(a,p[1]))[0]
            r.append([t1/4,city,round(float(diff[:t1].max()),2),a,len(x)/4,len(y)/4,tuple(l[-1])==tuple(rh[-1])])
            if inspect:r[-1].extend([tuple(sorted((first,second))),x[:t1],y[:t1]])
    return sorted(r,key=lambda row:row[:7],reverse=True)

root=Path('build/m319')
if __name__=='__main__':
    folder=sys.argv[1] if len(sys.argv)>1 else 'current'
    print('版本','近城','起點X','起點Y','長度','最大間距','同終點',sep='\t')
    for side in ('before',folder):
        data=json.loads((root/side/'mainland208-10-1.json').read_bytes())
        rows=listforks(data,'trails')
        for reach,city,gap,(x,y),_,_,same in rows:
            print('3.18' if side=='before' else '3.19',city,x,y,reach,gap,int(same),sep='\t')
        print(side,len(rows),sum(row[0] for row in rows),file=sys.stderr)
