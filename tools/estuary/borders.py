"""Project external coastal arcs onto the independent signed shoreline. No changes to shared inland arcs."""
from pathlib import Path
import csv, json
from collections import Counter
from copy import deepcopy
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d
import rasterio
import shapely as sh
import curves
from terrain import read,compact,water
from ink import river_strokes
from delta import baseline,OUT,WORK,SITE,X,Y,W,H
from roads import restore

atlas=read('survey')
prior=json.loads(restore('game/map-shores.js').split('=',1)[1].strip(';\n'))
ed=deepcopy(prior)
gis=read('gis-data')
rim=read('rim-districts')['sites']
field=np.memmap(WORK/'shore.raw','<i2','r',shape=(16800,17472))
with rasterio.open(SITE) as f:
    new=f.read(1)
old=baseline()
def coords(data,n):
    q=data['arcs'].get(str(abs(n)))
    if not q:q=atlas['arcs'][abs(n)-1]
    return (np.array(q).reshape(-1,2)/32)[::1 if n>0 else -1]
def shape(data,i):
    return data['shapes'].get(str(i), atlas['shapes'][i])
def poly(data,i):
    regions=[]
    for ring in shape(data,i)[0]:
        parts=[coords(data,k) for k in ring]
        assert all(np.array_equal(a[-1],b[0]) for a,b in zip(parts,parts[1:]+parts[:1])),i
        regions.append(sh.Polygon(np.vstack(parts)))
    return regions[0] if len(regions)==1 else sh.MultiPolygon(regions)
def put(n,line):
    a=np.rint(line*32).astype(int)
    a=a[np.r_[True,(np.diff(a,axis=0)!=0).any(axis=1)]]
    ed['arcs'][str(n)]=a.ravel().tolist()
def distance(p):
    q=(p+[312,300])*8-.5
    x,y=np.floor(q).astype(int).T
    u,v=(q-np.floor(q)).T
    return ((1-u)*((1-v)*field[y,x]+v*field[y+1,x])+u*((1-v)*field[y,x+1]+v*field[y+1,x+1]))/64
def follow(p):
    # Find the nearest zero crossing along the local normal. Respect mouths,
    # headlands and junctions even if the opposite bank is closer.
    t=curves.samples(p,.10)
    normal=np.gradient(gaussian_filter1d(t,3,axis=0),axis=0)[:,::-1]*[-1,1]
    normal/=np.maximum(1e-7,np.linalg.norm(normal,axis=1)[:,None])
    d=np.linspace(-.85,.85,35)
    profiles=distance((t[:,None]+normal[:,None]*d[None,:,None]).reshape(-1,2)).reshape(len(t),-1)
    crossings=(profiles[:,:-1]*profiles[:,1:])<=0
    near=np.argmin(np.where(crossings,abs(d[:-1]+.025),50),axis=1)
    shift=d[near]+.025
    shift[~crossings.any(1)]=0
    shift=gaussian_filter1d(shift,1.35)
    taper=np.clip(np.minimum(np.arange(len(t)),np.arange(len(t))[::-1])/6,0,1)
    g=gaussian_filter1d(t,2.2,axis=0)
    q=t+(normal*shift[:,None]+g-t)*taper[:,None]
    return sh.get_coordinates(sh.LineString(q).simplify(.052))
def estuary():
    # Clip the peninsula at the tidal heads, not along the navigation centre.
    # The upper reaches still carry administrative boundaries across rivers.
    region=sh.Polygon([(1066,836),(1064.75,829),(1064.5,823),(1064.3,819),
                       (1064.4,816.6),(1072,817.5),(1075,813.5),(1076.7,810.7),
                       (1076.3,808.1),(1079.5,805),(1086,804),(1090.7,805.2),
                       (1090.7,811),(1087,814),(1087,819),(1085,825),(1083,842),(1066,842)])
    import rasterio.features
    tr=rasterio.Affine(.125,0,X,0,.125,Y)
    parts=[sh.geometry.shape(g).buffer(0) for g,v in rasterio.features.shapes(new,mask=new==1,transform=tr)]
    ocean=sh.union_all(parts).intersection(region).buffer(.145).buffer(-.145).simplify(.06)
    # At both ends use a common anchor on the actual mainland contour.
    line=coords(ed,590)
    idx=np.where((line==[1087.9375,820.5625]).all(1))[0][-1]
    boundary=sh.Polygon([*line[idx:],[1064,836],[1063,803],[1092,803],[1092,821]])
    assert boundary.is_valid,sh.is_valid_reason(boundary)
    main,*isles=sorted(sh.get_parts(boundary.difference(ocean)),key=lambda a:-a.area)
    q=sh.get_coordinates(main.exterior)
    m=np.argmin(np.linalg.norm(q-line[idx],axis=1)); j=np.argmin(np.linalg.norm(q-line[-1],axis=1))
    assert np.array_equal(q[m],line[idx]) and np.array_equal(q[j],line[-1])
    seg=q[m:j+1] if m<j else np.vstack([q[m:],q[1:j+1]])
    if np.min(seg[:,0])<1064.1:
        seg=(q[j:m+1] if j<m else np.vstack([q[j:],q[1:m+1]]))[::-1]
    assert seg[:,0].min()>1064
    for n in (590,757):
        raw=coords(ed,n)
        k=np.where((raw==line[idx]).all(1))[0][-1]
        put(n,np.vstack([raw[:k],seg]))
    islands=[]
    for island in isles:
        if island.area<.16: continue
        n=max(map(int,ed['arcs']))+1
        q=sh.get_coordinates(sh.orient_polygons(island,exterior_cw=True).exterior)
        put(n,q)
        islands.append([n])
    print('estuary',len(seg),'vertices',len(islands),'islands')
    for i in (67,231,443):
        ed['shapes'][str(i)]=deepcopy(shape(prior,i))
        ed['shapes'][str(i)][0].extend(islands)
def revise():
    mask=cv2.dilate(curves.coast_mask(),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
    owners,interior=set(),set()
    for sites in atlas['dates'].values():
        count=Counter(abs(n) for i in sites.values() for ring in shape(prior,i)[0] for n in ring)
        owners.update(count)
        interior.update(n for n,k in count.items() if k>1)
    results=[]
    for n in sorted(owners-interior):
        raw=coords(ed,n)
        # Keep junctions 33 and 1004 on the original line. Refit variants
        # intersected themselves near 1% and in the raw contour respectively.
        if str(n) in ed['riverStrokes'] or n in (33,590,757,1004) or sh.LineString(raw).length<5:continue
        if not curves.coastal(raw,mask).any(): continue
        q=follow(raw)
        before,after=[np.abs(distance(curves.samples(p,.1))).clip(0,1).mean() for p in (raw,q)]
        if after>=before*.92 or not sh.LineString(q).is_simple: continue
        put(n,q)
        saved=coords(ed,n)
        actual=np.abs(distance(curves.samples(saved,.1))).clip(0,1).mean()
        assert actual<before and sh.LineString(saved).is_simple
        results.append([n,len(raw),len(saved),round(float(before),5),round(float(actual),5)])
    estuary()
    edited={int(n) for n,p in ed['arcs'].items() if prior['arcs'].get(n)!=p}
    print('resampled',len(results),next((r for r in results if r[0]==402),None))
    (OUT/'arcs.json').write_text(compact(results)+'\n')
    for n in edited:
        a=coords(ed,n)
        controls=curves.curve(a,mask)
        if controls: ed['curves'][str(n)]=controls
    assert ed['riverStrokes']==river_strokes(ed)
    return edited

def evaluate():
    shapes=sorted({i for sites in atlas['dates'].values() for i in sites.values()})
    touched=set()
    dy,dx=np.where(new!=old)
    sign=old[dy,dx].astype(int)-new[dy,dx]
    xs=X+(dx+.5)/8+1e-8
    ys=Y+(dy+.5)/8+1e-9
    # Reuse the 5.56 wet-title convention. In each 2-unit bin the
    # half-unit sample just SE of the centre contributes 16 subpixels.
    def surface(raster):
        return raster.reshape(H*2,4,W*2,4).sum(axis=(1,3))[2::4,2::4]>=8
    original=surface(water(X,Y,W,H))
    current=surface(new)
    j,k=np.where(current!=original)
    index=((Y+300)//2+j)*1092+(X+312)//2+k
    ed['surface']={'dry':index[~current[j,k]].tolist(),'wet':index[current[j,k]].tolist()}
    print('label cells',[(key,len(v)) for key,v in ed['surface'].items()])
    for i in shapes:
        original=poly(prior,i)
        after=poly(ed,i)
        g=after.symmetric_difference(original)
        flood=sh.contains_xy(after,xs,ys)
        if not flood.any() and g.is_empty: continue
        assert after.is_valid,(i,sh.is_valid_reason(after))
        touched.add(i)
        rings,area,runs=deepcopy(shape(ed,i))
        def weight(y):
            return (111.195**2/(26*30*64))*np.cos(np.radians(50-y/30))
        adjust=weight(ys[flood])@sign[flood]
        cells=np.zeros(1050*1092,dtype=bool)
        for a,b in runs:cells[a:b]=True
        for part in sh.get_parts(g):
            if part.is_empty:continue
            l,t=np.floor(part.bounds[:2]).astype(int)
            r,b=np.ceil(part.bounds[2:]).astype(int)
            if not (l<r and t<b):continue
            # Local dry-area symmetric differences, plus actual new water
            # inside the final shape. Every old cell counts exactly once.
            yy,xx=np.where(water(int(l),int(t),int(r-l),int(b-t))==0)
            xx=l+(xx+.5)/8+1e-8
            yy=t+(yy+.5)/8+1e-9
            picked=sh.contains_xy(part,xx,yy)
            adjust+=np.dot(weight(yy[picked]),np.where(sh.contains_xy(after,xx[picked],yy[picked]),1,-1))
            j,k=np.mgrid[(t+300)//2:(b+300)//2+1,(l+312)//2:(r+312)//2+1]
            xx,yy=k*2-311+1e-8,j*2-299+1e-9
            test=sh.intersects_xy(part,xx,yy)
            cells[(1092*j+k)[test]]=sh.contains_xy(after,xx,yy)[test]
        # The label index assigns by ring and centre. Wet costs live in
        # their own layer and must not leave holes in district ownership.
        newruns=np.flatnonzero(np.diff(np.r_[False,cells,False])).reshape(-1,2)
        ed['shapes'][str(i)]=[rings,area+round(float(adjust)),newruns.tolist()]
    before={i:poly(prior,i) for i in shapes}
    after={i:poly(ed,i) for i in shapes}
    seen=set()
    issues=set()
    rows=[]
    owners=[]
    for date,sites in atlas['dates'].items():
        region,used={},{}
        for key,i in sites.items():
            for ring in shape(ed,i)[0]:
                for n in ring:used.setdefault(abs(n),[]).append((key,n))
            region[i]=key
        assert all(len(a)==1 or len(a)==2 and a[0][1]==-a[1][1] for a in used.values())
        tree=sh.STRtree([after[i] for i in sites.values()])
        ids=list(sites.values())
        for key,i in sites.items():
            if i in touched:
                for j in tree.query(after[i]):
                    v=ids[j]
                    if i==v or (i,v) in seen:continue
                    seen.add((i,v))
                    excess=after[i].intersection(after[v]).area-before[i].intersection(before[v]).area
                    if excess>1e-7:issues.add((i,v,round(excess,4)))
            a=shape(ed,i)[1]
            seat=gis['dates'][date]['sites'].get(key)
            point=seat[0] if seat else (np.array(rim[key])-[72,50])*[26,-30]
            seated=after[i].covers(sh.Point(point))
            if not seated:issues.add((i,key,'seat'))
            adjacent=sorted({region2 for ring in shape(ed,i)[0] for n in ring for region2,r in used[abs(n)] if region2!=key})
            owners.append([date,key,i,shape(prior,i)[1],a,int(seated),' '.join(adjacent) or '-'])
        connected=any({key for key,_ in v}=={'beihai','donglai'} for v in used.values())
        hf,jj=[shape(ed,sites[k])[1] for k in ('hefei','jiujiang')]
        assert connected and hf<jj
        rows.append([date,len(sites),len(used),hf,jj,connected])
    print(len(touched),'shapes',len(owners),'seats',len(issues),'regressions',str(issues)[:420],flush=True)
    assert not issues
    for name,header,values in [('districts','period city shape prior_km2 current_km2 seated neighbors',owners),
                               ('epochs','period sites arcs hefei jiujiang jiaolai',rows)]:
        with (OUT/(name+'.tsv')).open('w') as stream:
            csv.writer(stream,delimiter='\t',lineterminator='\n').writerows([header.split()]+values)
    delta={k:{i:v for i,v in ed[k].items() if prior[k].get(i)!=v} for k in ('shapes','arcs','curves')}
    delta['surface']=ed['surface']
    (OUT/'interfaces.json').write_text(compact(delta)+'\n')
    Path('game/map-shores.js').write_text('// Dated district interfaces from tools/shore/valleys.py and tools/estuary/borders.py.\nglobalThis.GameShores='+compact(ed)+';\n')

if __name__=='__main__':
    revise()
    evaluate()
