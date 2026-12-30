"""Close short coastal gaps, only at documented exorheic outlets.

These are cartographic interpolations between two source resolutions, not
new navigable channels. Old coast and survey remain authoritative in China.
"""
import csv, json, sys
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from shapely.geometry import LineString, mapping
from skimage.graph import route_through_array
from rivers import z, out, size, protect, distances

def mouths(wet):
    records=json.loads((z/'profiles.json').read_text())
    labels=[];points=[]
    for source,name,mode,ll,v,_ in records:
        if mode!='model':continue
        for p,q in zip(ll,v):
            if q:points.append(p);labels.append((name,q/32))
    tree=cKDTree(np.array(points)*[26,30])
    locked=protect()
    trace=wet.copy()
    cv2.floodFill(trace,None,(519,10800),2,flags=8)
    assert trace[10800,519]==2 and (trace==2).sum()>100000000
    trials={}
    for f in sorted(z.glob('*-mouths.tsv')):
        for line in f.read_text().splitlines():
            key,a,b,area,q=map(float,line.split())
            if 92.5<a<127.9 and 14.8<b<43.3:continue
            d,k=tree.query([26*a,30*b])
            if d>10:continue
            name,width=labels[k]
            x,y=np.floor((np.asarray(points[k])-[60,60])*[208,-240]).astype(int)
            if not (200<x<size[1]-200 and 200<y<size[0]-200):continue
            if trace[y,x]!=1:continue
            sl=np.s_[y-180:y+181,x-180:x+181]
            yi,xi=np.where(trace[sl]==2)
            if not len(xi):continue
            mx,my=np.array([a-60,60-b])*[208,240]
            # Favour a low coastal outlet, not a nearby inland bend.
            order=(xi-180+x-mx)**2+(yi-180+y-my)**2
            i=order.argmin()
            end=[x+xi[i]-180,y+yi[i]-180]
            gap=round(float(order[i]**.5/8),2)
            if gap>11:continue
            lon,lat=points[k]
            if '--list' in sys.argv:print(int(key),name,round(width,2),np.round([lon,lat],3),np.round([a,b],3),np.round([60+end[0]/208,60-end[1]/240],3),gap,locked[sl].sum())
            trials[int(key)]=(name,width,[x,y],[mx,my],end)
    return trials,locked,trace


def reconnect():
    wet=np.unpackbits(np.fromfile(z/'upstream.bin','u1').reshape(size[0],-1),axis=1,bitorder='little')
    links,locks,ref=mouths(wet)
    dem=np.memmap(z/'height.raw','i2','r',shape=size)
    evidence=[];geos=[];panels=set()
    for key,(name,width,a,mid,end) in links.items():
        x,y=a
        sl=np.s_[y-180:y+181,x-180:x+181]
        field=wet[sl]
        height=np.maximum(dem[sl].astype('f'),0)
        delta=np.array([x-180,y-180])
        path=np.rint(np.array([a,mid,end])-delta).astype('i4')
        channel=np.ones(field.shape,'u1')
        cv2.polylines(channel,[path],False,0,1)
        distance=cv2.distanceTransform(channel,cv2.DIST_L2,5)
        cost=1+np.minimum(20,height/10)**2*.15+distance/9
        cost[field>0]*=.33
        # All new water must avoid locked transport and city samples.
        dry_lock=(locks[sl]>0)&(field==0)
        cost[cv2.dilate(dry_lock.astype('u1'),np.ones((7,7),'u1'))!=0]=1e6
        route,_=route_through_array(cost,(180,180),tuple(path[-1,::-1]),fully_connected=True)
        xy=np.array(route,dtype=float)[:,::-1]
        d=np.linalg.norm(np.diff(xy,axis=0),axis=1).sum()/8
        status='connected'
        if d>13:status='long or divergent'
        elif cost[tuple(np.array(route).T)].max()>1000:status='protected'
        elif field[180,180]==0:status='unmatched'
        else:
            xy=gaussian_filter1d(xy,min(6,len(route)/6),axis=0,mode='nearest')
            xy[0]=[180,180];xy[-1]=path[-1]
            shape_mask=np.zeros_like(field)
            for p,t in zip(np.rint(xy).astype('i4'),np.linspace(0,1,len(xy))):
                cv2.circle(shape_mask,p,round(4*width*(1+.30*t*t)),1,-1)
            shape_mask[dry_lock]=0
            proposed=field|shape_mask
            trace=proposed.copy()
            cv2.floodFill(trace,None,(180,180),2,flags=8)
            if not np.any((trace==2)&(ref[sl]==2)):status='protected'
            elif np.array_equal(proposed,field):status='already connected'
            else:
                field[:]=proposed
                line=LineString((xy+delta+.5)/[208,-240]+[60,60]).simplify(.0025)
                geos.append(dict(type='Feature',geometry=mapping(line),properties=dict(
                    hydro_id=key,river=name,width=width,basis='inferred tidal reach')))
                for y0 in range((y-300)//1200,(y+300)//1200+1):
                    for x0 in range((x-300)//1248,(x+300)//1248+1):
                        if 0<=x0<14 and 0<=y0<14:panels.add(14*y0+x0)
        evidence.append((key,name,width,round(float(d),2),status))
    sea=wet.copy()
    cv2.floodFill(sea,None,(519,10800),2,flags=8)
    for key,name,width,d,status in evidence:
        if status=='connected':
            x,y=links[key][2]
            assert sea[y,x]==2
    assert {41114851,41141330,41159039}<={k for k,_,_,_,s in evidence if s=='connected'}
    print('Mouth adjustments',len(geos),'of',len(evidence))
    with (out/'outlets.tsv').open('w') as f:
        writer=csv.writer(f,delimiter='\t',lineterminator='\n')
        writer.writerow(['hydro_id','name','width','length','status'])
        writer.writerows(evidence)
    (z/'outlets.json').write_text(json.dumps(geos,ensure_ascii=False))
    (z/'outlet-panels.txt').write_text(' '.join(map(str,sorted(panels))))
    del sea,ref,locks
    distances(wet,'wet.bin')
if __name__=='__main__':reconnect()
