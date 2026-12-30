"""Preserve the connections of all pre-existing water bodies after narrowing."""
import numpy as np
import cv2
from scipy.spatial import cKDTree

def repair(old,wet,check=False):
    # Compare labels within overlapping windows. If a historical side channel
    # used to join a bend and now falls just short, reinstate only that neck.
    patches=0
    for y in range(0,len(old),640):
        t=max(0,y-128)
        a=old[t:y+768]>0
        b=wet[t:y+768]
        for iteration in range(80):
            missing=(a & (b==0)).astype('u1')
            count,m=cv2.connectedComponents(missing)
            _,n=cv2.connectedComponents(b)
            adjacent=cv2.dilate(missing,np.ones((3,3),'u1')) & b
            yy,xx=np.nonzero(adjacent)
            if not len(xx):break
            xy=np.c_[xx,yy]
            nbr=n[yy,xx]
            # Build all contacts between a removed patch and retained water.
            edges=[]
            for i,j in [(0,1),(1,0),(-1,0),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)]:
                piece=m[(yy+i).clip(0,len(b)-1),(xx+j).clip(0,b.shape[1]-1)]
                sel=np.flatnonzero(piece)
                edges.append(np.column_stack((piece[sel],nbr[sel],sel)))
            edges=np.concatenate(edges)
            if len(edges)==0:break
            low=np.full(count,np.iinfo('i4').max,'i4')
            high=np.zeros(count,'i4')
            np.minimum.at(low,edges[:,0],edges[:,1])
            np.maximum.at(high,edges[:,0],edges[:,1])
            ids=np.where(low<high)[0]
            if not len(ids):break
            changes=0
            for k in ids:
                group=edges[edges[:,0]==k]
                p,q=[xy[group[group[:,1]==v,2]] for v in [low[k],high[k]]]
                dist,idx=cKDTree(q).query(p)
                i=dist.argmin()
                x1,y1=p[i];x2,y2=q[idx[i]]
                if y>0 and max(y1,y2)<24 or y+768<len(old) and min(y1,y2)>=len(b)-24:continue
                if check:raise AssertionError((int(x1),int(y1+t),float(dist[i])))
                # Extend the reinstated bend far enough to reach both banks.
                r=int(dist[i])+12+iteration*3
                sl=np.s_[max(0,y1-r):y1+r+1,max(0,x1-r):x1+r+1]
                b[sl][m[sl]==k]=1
                changes+=1
            patches+=changes
            if not changes:break
        else:raise RuntimeError('unable to reconnect side arms')
    print('Restored necks' if not check else 'Lost junctions',patches,flush=True)
