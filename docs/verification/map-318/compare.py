"""Compare fitted paths, not the unchanged simulation polylines or SVG element counts."""
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path
import math,json,sys,re,hashlib

root=Path("build/m318")
folder=sys.argv[1] if len(sys.argv)>1 else 'current'
sample=.35
tol=4.5

@cache
def draw(a,c,b):
    if c is None:
        n=max(1,math.ceil(math.dist(a,b)/sample))
        return tuple((a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n) for i in range(1,n))+ (b,)
    n=max(1,math.ceil((math.dist(a,c)+math.dist(c,b))/sample))
    return tuple(((1-t)**2*a[0]+2*(1-t)*t*c[0]+t*t*b[0],(1-t)**2*a[1]+2*(1-t)*t*c[1]+t*t*b[1]) for t in (i/n for i in range(1,n)))+(b,)

@cache
def length(a,c,b):
    total=0
    for p in draw(a,c,b):
        total+=math.dist(a,p)
        a=p
    return total

@cache
def curve(d):
    edges=[]
    roots=set()
    for part in d.split('M')[1:]:
        for op,args in re.findall('([MLQ])([^MLQ]+)','M'+part):
            p=tuple(map(float,args.split()))
            if op=='M':
                roots.add(p)
            else:
                edges.append((a,p[:2] if op=='Q' else None,p[-2:]))
            a=p[-2:]
        roots.add(a)
    return edges,roots

def graph(paths):
    g=defaultdict(set)
    anchors=set()
    edges=set()
    size=duplicates=zeros=0
    for d in paths:
        rows,ends=curve(d)
        for a,c,b in rows:
            if a==b:
                zeros+=1
                continue
            key=(min(a,b),c,max(a,b))
            duplicates+=int(key in edges)
            edges.add(key)
            size+=length(a,c,b)
            g[a].add((b,c))
            g[b].add((a,c))
        anchors.update(ends)
    anchors.intersection_update(g)
    anchors.update(p for p,v in g.items() if len(v)!=2)
    return g,anchors,dict(length=round(size,3),duplicates=duplicates,zero=zeros,edges=len(edges))

def groups(g,anchors):
    left=set(g)
    parts=set()
    while left:
        work=[left.pop()]
        for p in work:
            for q,c in g[p]:
                if q in left:
                    left.remove(q)
                    work.append(q)
        parts.add(frozenset(anchors.intersection(work)))
    return parts

def within(p,points):
    return any(abs(p[0]-x)<tol and abs(p[1]-y)<tol and math.dist(p,(x,y))<=tol for x,y in points)

def trace(g,path,anchors):
    # Keep all old junctions fixed. Find a local walk with the same terminals,
    # then check the reverse distance so no outward bend is silently dropped.
    start,finish=path[0][0],path[-1][-1]
    old=[start]
    for e in path:old.extend(draw(*e))
    todo=[start]
    prev={start:None}
    for p in todo:
        if finish in prev: break
        for q,c in sorted(g[p],key=str):
            if q in prev or q in anchors and q!=finish:continue
            if all(within(pt,old) for pt in draw(p,c,q)):
                prev[q]=p,c
                todo.append(q)
    if finish not in prev:return 'disconnected'
    new=[finish]
    p=finish
    while p!=start:
        q,c=prev[p]
        new.extend(draw(p,c,q))
        p=q
    if not all(within(pt,new) for pt in old):return 'lost bend'

def compare(old,now):
    g,anchors,a=graph(old)
    h,_,b=graph(now)
    errors=[]
    missing=anchors-h.keys()
    loose=[p for p,v in h.items() if len(v)==1 and p not in anchors]
    if missing:errors.append(['missing',sorted(missing)])
    if loose:errors.append(['loose',sorted(loose)])
    if groups(g,anchors)!=groups(h,anchors):errors.append(['components'])
    if b['duplicates'] or b['length']>a['length'] or b['zero']>a['zero']:errors.append(['geometry',b])
    visited=set()
    count=changed=0
    for start in sorted(anchors):
        for q,c in sorted(g[start],key=str):
            if (start,c,q) in visited:continue
            p=start
            path=[]
            while True:
                visited.update([(p,c,q),(q,c,p)])
                path.append((p,c,q))
                if q in anchors:break
                p,(q,c)=q,next(e for e in g[q] if e!=(p,c))
            count+=1
            if all((b1,c1) in h.get(a1,()) for a1,c1,b1 in path):continue
            changed+=1
            failure=trace(h,path,anchors)
            if failure:errors.append([failure,path[0][0],path[-1][-1]])
    if len(visited)!=sum(map(len,g.values())):errors.append(['unvisited edges'])
    return dict(before=a,after=b,saved=round(a['length']-b['length'],3),anchors=len(anchors),runs=count,changed=changed,
                forks=sum(len(v)>2 and p not in anchors for p,v in h.items()),errors=errors)

boards={}
cache_data={}
for p in sorted((root/'before').glob('*.json')):
    before=json.loads(p.read_bytes())
    now=json.loads((root/folder/p.name).read_bytes())
    assert all(before[k]==now[k] for k in before if k not in ('trails','close')),p
    for i,d in enumerate(before['roads']):
        if d in before['arrows']:assert before['trails'][i]==now['trails'][i]
    pair=before['trails'],now['trails']
    key=hashlib.sha256(str(pair).encode()).digest()
    if key not in cache_data:
        result=compare(*pair)
        cache_data[key]=result
        if result['errors']:print(p.name,result['errors'][:4],flush=True)
    boards[p.stem]=cache_data[key]
assert len(boards)==90==len(list((root/folder).glob('*.json')))
print(len(cache_data),'layouts,',len(boards),'paired, reduction',min(r['saved'] for r in boards.values()),max(r['saved'] for r in boards.values()))
print('208',str(boards['mainland208-10-1'])[:560])
(root/(folder+'-comparison.json')).write_text(json.dumps(boards,indent=1)+'\n')
assert all(not r['errors'] for r in boards.values())
assert boards['mainland208-10-1']['saved']>0
