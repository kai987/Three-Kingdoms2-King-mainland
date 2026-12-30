"""Conflate dry geometry offline. All quoted trips and visible roads read the same paths."""
import json,itertools,math
from pathlib import Path
from collections import defaultdict
import shapely as sh
from shapely.geometry import LineString
import numpy as np
out=Path('build/m511')
source=(out/'before/map-gis-data.js').read_text()
header,raw=source.split('GameGISData=')
header=header.replace('centres.py','centres.py and tools/map-511/roads.py')
data=json.loads(raw.strip()[:-1])
dates=defaultdict(set)
for name,e in data['dates'].items():
    for i in e['roads']:dates[i].add(name)
roads=data['roads']
near=defaultdict(list)
pieces={}
for i,(a,b,parts,pier) in enumerate(roads):
    for j,(wet,p) in enumerate(parts):
        if wet or len(p)<2:continue
        pieces[i,j]=p
        for flip in (False,True):
            near[tuple(p[-int(flip)])].append((i,j,flip))

def oriented(k):
    i,j,back=k
    p=pieces[i,j]
    return p[::-1] if back else p

def candidates():
    for values in near.values():
        for k,h in itertools.combinations(values,2):
            if k[0]==h[0] or not dates[k[0]]&dates[h[0]]:continue
            p,q=oriented(k),oriented(h)
            if p==q:continue
            same=p[-1]==q[-1]
            if same and k[2]:continue
            u,v=LineString(p),LineString(q)
            if min(u.length,v.length)<1.25:continue
            if same:
                d=sh.hausdorff_distance(u,v,densify=.3)
                yield k,h,'pair',min(u.length,v.length),d
                continue
            stations=np.arange(0,min(u.length,v.length),.4)
            diff=sh.distance(sh.line_interpolate_point(u,stations),sh.line_interpolate_point(v,stations))
            n=next(iter(np.flatnonzero(diff>1.8)),len(diff))
            if n<7:continue
            d=max(diff[:n])
            if d<.015 and n==len(diff):continue
            yield k,h,'fork',stations[n-1],d
def report(tag):
    rows=list(candidates())
    tab=['a\tb\ttype\tlength\tgap\tconnections']
    for k,h,kind,n,d in sorted(rows,key=lambda r:-r[3]):
        tab.append(f"{k}\t{h}\t{kind}\t{n:.3f}\t{d:.3f}\t{'/'.join(':'.join(roads[i][:2]) for i in [k[0],h[0]])}")
    (out/(tag+'.tsv')).write_text('\n'.join(tab)+'\n')
    print(tag,len(rows),'pairs',sum(r[2]=='pair' for r in rows),'gap>2',sum(r[-1]>2 for r in rows))
report('baseline')

def turn(a,b,c):
    x,y=b[0]-a[0],b[1]-a[1]
    u,v=c[0]-b[0],c[1]-b[1]
    return abs(math.degrees(math.atan2(x*v-y*u,x*u+y*v)))

def dry(a,b):
    # Supercover every intersected cell, not just the two nearest vertices.
    cuts={0.,1.}
    for m,n in zip(a,b):
        if m!=n:
            for u in range(int(min(m,n)*8)+1,math.ceil(max(m,n)*8)):
                cuts.add((u/8-m)/(n-m))
    t=sorted(cuts)
    for l,r in zip(t,t[1:]):
        k=(l+r)*.5
        x,y=[int((u+(v-u)*k)*8) for u,v in zip(a,b)]
        if wet[y,x]>0:return False
    return True
wet=np.memmap(out/'shore.raw','i2','r',shape=(14400,14976))

changed=[]
def replace(key,p,why):
    old=pieces[key]
    if old==p:return
    assert old[0]==p[0] and old[-1]==p[-1]
    line=LineString(p)
    assert line.is_simple and line.length<LineString(old).length*1.1+.15
    changed.append([*key,why,len(old),len(p)])
    old[:]=p

# The two parallel south-bank traces skirt the same knoll and reach the
# same ford. Use a single three-way node on the terrace, away from the water.
assert [roads[i][:2] for i in [54,55,89]]==[['fengyi','hongnong'],['fengyi','jingzhao'],['hongnong','jingzhao']]
f=pieces[54,2]
g=pieces[55,2]
h=pieces[89,0]
assert f[:3]==g[:3]
# Continue along the existing, more inland trunk instead of touching the shore.
# Three arms approach the fork roughly 120 degrees apart. Leaving the old
# trunk unchanged would force eastbound travellers into a sharp reversal.
junction=[983.84,463.47]
trunk=h[:58]+[[984.30,463.47],junction]+h[60:]
replace((89,0),trunk,'terrace fork')
arm=[f[0],[982.95,462.03],[983.35,462.47],[983.55,462.98],junction]
branch=[*arm,*h[60:]]
east=[*arm,*h[58::-1]]
print('junction',junction,[(a,b) for a,b in zip(arm,arm[1:]) if not dry(a,b)])
assert all(dry(a,b) for a,b in zip(arm,arm[1:]))
replace((54,2),east,'Hongnong')
replace((55,2),branch,'Jingzhao')
assert branch[-1]==h[-1]
# Never move a crossing, a harbour, or either endpoint. Snap only consecutive
# dry sections emanating from the same end, in the same playable epoch.
index=defaultdict(list)
pairs=defaultdict(list)
def remember(k):
    p=pieces[k]
    for v in (False,True):
        key=(*k,v)
        start,end=tuple(p[-int(v)]),tuple(p[int(v)-1])
        index[start].append(key)
        pairs[start,end].append(key)

def station(p):
    return np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.array(p),axis=0),axis=1))]

def options(k,left):
    p=pieces[k][::left]
    result=[(0,0,[],None)]
    if len(p)<4:return result
    path=LineString(p);at=station(p)
    for h in index[tuple(p[0])]:
        if k[0]==h[0] or not dates[k[0]]&dates[h[0]]:continue
        q=oriented(h)
        if q[-1]==p[-1] or len(q)<3:continue
        s=station(q)
        # Compare directed stationing and point-to-path error together. This
        # prevents crossing a switchback or jumping across a different bank.
        dist=sh.distance(sh.line_interpolate_point(path,s),sh.points(q))
        bad=np.flatnonzero((dist>1.85)|(s>at[-1]))
        stop=int(bad[0]) if len(bad) else len(q)
        if s[stop-1]<3:continue
        # Leave a tangent-aligned branch. Both links at the new join must
        # turn less than 30 degrees. Keep shorter options for a second fork.
        prev=1e6
        for i in range(stop-1,0,-1):
            if s[i]<3:break
            if s[i]>prev-2:continue
            if i<len(q)-1 and math.dist(q[i],q[i+1])<.02:continue
            for j in range(max(1,int(np.searchsorted(at,s[i]-.45))),min(len(p),np.searchsorted(at,s[i]+2.75))):
                gap=math.dist(q[i],p[j])
                if not .12<gap<2.7 or j==len(p)-1:continue
                if max(turn(q[i-1],q[i],p[j]),turn(q[i],p[j],p[j+1]))>30:continue
                if i+1<len(q) and turn(q[i-1],q[i],q[i+1])>43:continue
                if not dry(q[i],p[j]):continue
                # Reject a late rejoin after routes were already separate.
                if max(sh.distance(LineString(q[:i+1]),sh.points(p[:max(1,j-2)])))>1.65:continue
                if not np.all(dist[:i+1]<1.85):continue
                result.append((s[i]-.25*gap,j,q[:i+1],h))
                prev=s[i]
                break
    return result

# Freeze each canonical section once. A later dated variant can only join it,
# never mutate it. Short bridges, date-only stubs and distinct valley roads stay.
fixed={(54,2),(55,2),(89,0)}
for k in sorted(fixed):remember(k)
for k in sorted(set(pieces)-fixed,key=lambda k:(-len(dates[k[0]]),k)):
    p=pieces[k]
    old=LineString(p)
    for h in pairs[tuple(p[0]),tuple(p[-1])]:
        if not dates[k[0]]&dates[h[0]]:continue
        q=oriented(h)
        if p==q:break
        ref=LineString(q)
        if ref.is_simple and sh.hausdorff_distance(old,ref,densify=.3)<1.8 and ref.length<old.length*1.1+.15:
            replace(k,q,'same ends');break
    else:
        if old.length>3:
            options1,options2=options(k,1),options(k,-1)
            choices=sorted(((u[0]+v[0],u,v) for u in options1 for v in options2 if u[1]+v[1]<len(p)-1),key=lambda row:-row[0])
            for rank,(_,i,left,a),(_,j,right,b) in choices:
                if not rank:break
                chain=left+p[i:len(p)-j]+right[::-1]
                if chain==p:break
                curve=LineString(chain)
                if not curve.is_simple or curve.length>=old.length*1.08:continue
                if sh.hausdorff_distance(curve,old,densify=.3)>1.8:continue
                replace(k,chain,'fork');break
    remember(k)
# Secondary review of mid-route overlaps. Use the same dry trunk even where
# a port route begins/ends part way along a neighbouring intercity road.
# Freeze the long shared side, only attach near its consecutive vertices.
def splice(k,h,target):
    p,q=pieces[k],pieces[h]
    line,other=LineString(p),LineString(q)
    pc,qc=line.project(sh.Point(target)),other.project(sh.Point(target))
    def heading(path,mid):
        return np.subtract(path.interpolate(min(path.length,mid+2)).coords[0],path.interpolate(max(0,mid-2)).coords[0])
    backward=np.dot(heading(line,pc),heading(other,qc))<0
    if backward:q,other,qc=q[::-1],other.reverse(),other.length-qc
    def bridges(a,b,limit,end):
        if a[0]==b[0]:return [(0,0,0)]
        s,t=station(a),station(b)
        result=[]
        for i in np.flatnonzero((s<=limit-.45)&(s>=limit-24)):
            for j in np.flatnonzero((t<=end-.15)&(t>=end-26)):
                if not j or i+1==len(a):continue
                gap=math.dist(b[j],a[i])
                if not .12<gap<4:continue
                if max(turn(b[j-1],b[j],a[i]),turn(b[j],a[i],a[i+1]))>30:continue
                if i and turn(a[i-1],a[i],b[j])<130:continue
                if abs((limit-s[i])+gap-(end-t[j]))>2.4:continue
                if not dry(a[i],b[j]):continue
                result.append((s[i]+gap*.4,i,j+1))
        return sorted(result)[:24]
    start=bridges(p,q,pc,qc)
    finish=bridges(p[::-1],q[::-1],line.length-pc,other.length-qc)
    for _,i,j,end,v in sorted((r+s,i,j,len(p)-a,len(q)-b) for r,i,j in start for s,a,b in finish):
        joined=q[:j]+p[i:end]+q[v:]
        if joined==q or len(p[i:end])<2:continue
        if LineString(p[i:end]).length<4:continue
        curve=LineString(joined)
        if not curve.is_simple or curve.length>other.length*1.06:continue
        if sh.hausdorff_distance(curve,other,densify=.33)>2.25:continue
        shared=LineString(p[i:end])
        if shared.distance(sh.Point(target))>1.86:continue
        prev=pieces[h][:]
        for item in pieces:
            if pieces[item]==prev:replace(item,joined[::-1] if backward else joined,'interior')
            elif pieces[item]==prev[::-1]:replace(item,joined if backward else joined[::-1],'interior')
        print('share',k,h,round(shared.length,2))
        return True
    print('separate',k,h,len(start),len(finish))
    return False

for i,j,a,b,x,y in [
 (563,2,562,2,593.51,983.33),(506,4,531,0,857.18,1162.31),
 (499,0,537,0,1441.07,406.35),(538,6,542,2,164.1,684.14),
 (59,0,482,0,937.20,472.06),(331,2,341,2,943.82,692.47),
 (499,0,535,0,1415.61,358.28),(50,2,164,0,1151.29,300.29),
 (499,0,536,0,1435.14,393.35),(221,0,453,0,1085.12,469.32),
 (221,0,452,0,1085.12,469.32),(80,2,87,0,1062.61,434.24),
 (5,0,375,4,1147.68,366.06)]:
    if not splice((i,j),(a,b),(x,y)):splice((a,b),(i,j),(x,y))

# The long Lelang–Gaya journey coexists with the three local legs at every
# opening. Share those beds, easing the Baekje turn on the dry approach.
assert all(len(dates[i])==30 for i in (499,535,536,537))
def bend(a,b,c):
    return [[round((1-t)**2*x+2*t*(1-t)*y+t*t*z,6) for x,y,z in zip(a,b,c)] for t in np.arange(.125,1,.125)]
def check(k,row):
    orig=pieces[k]
    prev=set((tuple(a),tuple(b)) for a,b in zip(orig,orig[1:]))
    bad=[(a,b) for a,b in zip(row,row[1:]) if (tuple(a),tuple(b)) not in prev and not dry(a,b)]
    assert not bad,(k,bad[:2])
    print('reviewed',k,round(LineString(row).length,2),round(LineString(orig).length,2))
    replace(k,row,'terrace')
a,b,c=(pieces[i,0] for i in (535,536,537))
assert a[-1]==b[0] and b[-1]==c[0]
check((499,0),a[:-2]+bend(a[-3],a[-1],b[2])+b[2:]+c[1:])
p,q=pieces[50,2],pieces[164,0]
check((50,2),p[:17]+bend(p[16],[1152.18,304.45],q[10])+q[10:13]+bend(q[12],[1152.12,297.5],p[94])+p[94:])
p,q=pieces[5,0],pieces[375,4]
# Ease the final approach to the Hejian landing before it meets the bank.
u=[1146.61,366.41]
check((375,4),q[:2]+bend(q[1],[1151.85,362.32],p[19])+p[19:16:-1]+bend(p[17],[1147.42,366.32],u)+[u]+bend(u,[1145.40,366.55],q[-2])+q[-2:])

# A second pass sampling the opposite side located two port accesses:
# use the longer trunk through to the last dry fork before either quay.
a,b=pieces[464,0],pieces[466,0]
assert a[:1]==b[:1] and a[:13]==pieces[266,4][-1:-14:-1]
check((466,0),a[:5]+bend(a[4],[1112.34,512.08],b[-1])+b[-1:])
a,b=pieces[563,2],pieces[562,2]
assert a[39]==b[35]
check((562,2),b[:35]+a[39:42]+bend(a[41],[589.61,989.09],b[40])+b[40:])

assert all(roads[i][2][j][0]==0 for i,j in pieces)
print('changes',len(changed),'of',len(pieces),'pieces')
report('post')
(out/'merges.tsv').write_text('road\tpart\tmethod\told_points\tpoints\n'+''.join('\t'.join(map(str,row))+'\n' for row in changed))
(out/'after/map-gis-data.js').write_text(header+'GameGISData='+json.dumps(data,separators=(',',':'),ensure_ascii=False)+';\n')
