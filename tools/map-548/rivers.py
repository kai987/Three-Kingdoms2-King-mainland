"""Reconcile cross-border channels on one global 8-cell/unit water grid."""
from pathlib import Path
import json, sys
import fiona, shapely as sh, numpy as np, cv2
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from scipy.optimize import isotonic_regression
from shapely.geometry import shape, LineString
sys.path.insert(0,'tools/map-512')
from sites import city_positions
from junctions import repair

cv2.setNumThreads(1)
z=Path('build/m548')
out=Path('docs/verification/map-548')
db=Path('docs/verification/map-545/world.gpkg')
extent=sh.box(60,-10,144,60)
size=(16800,17472)
core=np.s_[2400:,2496:]
origin=np.array([312,300])
def js(name,key):
    return json.loads(Path('game/map-'+name+'-data.js').read_text().split(key+'=')[1].rstrip(';\n'))
gis=js('gis','GameGISData')
rim=js('rim','GameRimData')
def load_old():
    west=np.memmap('build/m510/shore.raw','<i2','r',shape=size)
    old=np.empty(size,'i2')
    old[:2400]=west[:2400]
    old[2400:,:2496]=west[2400:,:2496]
    old[core]=np.memmap('build/m511/shore.raw','<i2','r',shape=(14400,14976))
    return old

def protect():
    mask=np.zeros(size,'u1')
    def keep(ps,r=7):
        a=np.rint((np.array(ps)+origin)*8-.5).astype('i4')
        if len(a)==1:cv2.circle(mask,a[0],r,1,-1)
        elif len(a)>1:cv2.polylines(mask,[a],False,1,r*2)
    for _,_,parts,pier in gis['roads']:
        for wet,ps in parts:keep(ps,12 if wet else 6)
        if pier:keep(pier,16)
    for _,span,links in gis['ferries']:
        for ps in [span,*links]:keep(ps,12)
    for a,b,_ in gis['ports'].values():keep([a,b],20)
    for _,ps,_ in gis['paths'].values():keep(ps,10)
    for _,_,ps,spans in rim['routes']:
        # Same quadratic curves as the map and march engine.
        last=np.array(ps[0])
        curve=[last]
        for p,q in zip(np.array(ps)[1:],np.array(ps)[2:]):
            end=(p+q)*.5
            curve.extend([(1-t)**2*last+2*t*(1-t)*p+t*t*end for t in np.linspace(0,1,101)[1:]])
            last=end
        keep([*curve,ps[-1]],7)
        for ends in spans:keep(ends,16)
    sites=set()
    for _,_,_,p,c in city_positions(gis):
        sites.update((tuple(p),tuple(c)))
    for _,_,x,y in rim['markers']:sites.add((x,y))
    for p in sites:keep([p],27)
    return mask

def channels():
    # The 208 survey takes priority over modern courses in the historical atlas.
    with fiona.open(db,layer='hydro_survey') as f:
        for r in f:
            yield 'survey',r.properties['river'],shape(r.geometry)
    with fiona.open('zip://build/m510/rivers_lake_centerlines.zip') as f:
        for r in f.filter(bbox=extent.bounds):
            if r.properties['featurecla']!='River':continue
            g=shape(r.geometry).intersection(extent)
            for line in sh.get_parts(g):
                if line.geom_type=='LineString':
                    yield 'NE',r.properties['name'] or 'unnamed',line

def profiles(old):
    # Area controls continuity in arid reaches where modern discharge may drop
    # through evaporation or abstraction. Rank is never used as a width.
    flow=np.fromfile(z/'flow.bin','f').reshape(-1,4)
    tree=cKDTree(flow[:,:2]*[26,30])
    seeds=np.zeros(size,'u1')
    records=[]
    for source,name,line in list(channels()):
        if '--trace' in sys.argv:print(source,name,len(line.coords),flush=True)
        g=LineString(sh.get_coordinates(line)*[26,30])
        if g.length<.1:continue
        steps=np.linspace(0,g.length,1+int(np.ceil(g.length*2)))
        ll=sh.get_coordinates(sh.line_interpolate_point(g,steps))/[26,30]
        dd,ii=tree.query(ll*[26,30],k=10)
        # Prefer the trunk at a split without jumping between parallel valleys.
        area,flowrate=flow[ii,2],flow[ii,3]
        pos=np.arange(len(ll)),np.argmax(np.log(area)*.30-dd,axis=1)
        a,q=area[pos],flowrate[pos]
        match=dd[pos]<3.5
        pix=np.floor((ll-[60,60])*[208,-240]).astype(int)
        x,y=pix.T
        water=old[y.clip(0,size[0]-1),x.clip(0,size[1]-1)]/64
        near=water>-.55
        if source=='NE':
            near&=~((ll[:,0]>=92.5)&(ll[:,0]<=127.9)&(ll[:,1]>=14.8)&(ll[:,1]<=43.3))
        # No inventing waterways on dry land. Keep unmatched historical sections.
        trusted=match&near
        if not np.any(trusted):
            records.append([source,name,'unmatched',ll.tolist(),[],0])
            continue
        values=.42+.62*(a/10000)**.39+.40*(q/300)**.35
        values=np.interp(steps,steps[trusted],values[trusted])
        base=np.median(np.lib.stride_tricks.sliding_window_view(np.pad(np.clip(values,.80,6.6),6,mode='edge'),13),axis=1)
        # Geometry can run either way. Infer downstream from the robust
        # trend, not longitude, point order or the direction of a tile.
        trend=np.dot(steps-steps.mean(),base-base.mean())
        w=isotonic_regression(base,increasing=trend>=0).x
        w=gaussian_filter1d(w,6,mode='nearest')
        # Short terminal distributaries carry only a fraction of the flow.
        if name=='Indus' and ll[:,1].max()<24.2:w*=.44
        w=np.maximum(.75,w)
        # Keep long unmatched sections on their measured banks.
        accepted=near.copy()
        idx=np.flatnonzero(trusted)
        at=idx.searchsorted(np.arange(len(trusted)))
        gap=np.minimum(abs(np.arange(len(trusted))-idx[at.clip(max=len(idx)-1)]),abs(np.arange(len(trusted))-idx[at-1]))
        accepted&=gap<23
        if source=='NE':
            # Avoid an extra branch where a completely different old line passes nearby.
            if accepted.mean()<.35:accepted[:]=False
        values=np.where(accepted,np.rint(w*32),0).astype('u1')
        # Densify between samples so radius varies independently of vertex spacing.
        d=np.linspace(0,g.length,1+int(np.ceil(g.length*16)))
        xy=sh.get_coordinates(sh.line_interpolate_point(g,d))
        # Round sub-width meanders without displacing branches or endpoints.
        if len(xy)>20:
            smooth=gaussian_filter1d(xy,10,mode='nearest',axis=0)
            ease=np.clip(np.minimum(d,g.length-d)/1.5,0,1)[:,None]
            xy+=np.clip(smooth-xy,-.48,.48)*ease
        xs,ys=np.floor((xy-[1560,1800])*[8,-8]).astype(int).T
        weights=values[np.rint(d/steps[-1]*(len(steps)-1)).astype(int)]
        np.maximum.at(seeds,(ys.clip(0,size[0]-1),xs.clip(0,size[1]-1)),weights)
        records.append([source,name,'model' if accepted.any() else 'unmatched',np.round(ll,6).tolist(),values.tolist(),int(match.sum())])
    (z/'profiles.json').write_text(json.dumps(records,ensure_ascii=False,separators=(',',':')))
    print('Profiles',len(records),sum(r[2]=='model' for r in records),'matched',flush=True)
    return seeds

def waterbodies():
    # Neutral weights on open water, natural lakes and established surveyed channels.
    mask=np.zeros(size,'u1')
    with fiona.open('zip://build/m510/lakes.zip') as f:
        for r in f.filter(bbox=extent.bounds):
            if r.properties['featurecla'] in ('Reservoir','Lake Centerline'):continue
            for g in sh.get_parts(shape(r.geometry).intersection(extent)):
                if g.geom_type=='Polygon':
                    pts=np.rint((sh.get_coordinates(g.exterior)-[60,60])*[208,-240]).astype('i4')
                    cv2.fillPoly(mask,[pts],1)
    with fiona.open(db,layer='navigable') as f:
        for r in f:
            xy=np.rint((sh.get_coordinates(shape(r.geometry))-[60,60])*[208,-240]).astype('i4')
            cv2.polylines(mask,[xy],False,1,int(8*r.properties['width'])+10)
    return mask


def carve(old,seeds,guard):
    safe=waterbodies()
    safe|=guard
    # Do not pinch a bay, lake or broad estuary to the width of its river.
    safe[old>256]=1
    newer=np.empty(size,'u1')
    for y in range(0,size[0],400):
        t=max(0,y-96)
        sl=np.s_[t:y+496,:]
        section=np.s_[y-t:y-t+400,:]
        seeds_here=seeds[sl]
        bank=old[sl]/8.
        wet=bank>0
        if seeds_here.any():
            dist,label=cv2.distanceTransformWithLabels((seeds_here==0).astype('u1'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
            radii=np.r_[0,seeds_here[seeds_here!=0]][label]/8.
            # Continuous transition into quays, historic fords, navigable bends
            # and unmodelled bays. The signed field is in 1/8-unit samples.
            safe_dist=cv2.distanceTransform(1-safe[sl],cv2.DIST_L2,5)
            alpha=np.clip(safe_dist/38,0,1)*np.clip((44-dist)/16,0,1)
            # Fade to the legacy banks where the old course diverges from
            # the measured centreline. Avoid leaving old water rings.
            morph=bank*(1-alpha)+(radii-dist)*alpha
            wet=morph>0
        newer[y:y+400]=wet[section]
    # Remove only isolated remnants of edited river edges. Locks are immutable.
    for y in range(0,size[0],400):
        t=max(0,y-64)
        block=newer[t:y+464]
        prior=old[t:y+464]>0
        for value in (1,0):
            n,labels,stats,_=cv2.connectedComponentsWithStats((block==value).astype('u1'))
            small=stats[:,4]<240
            small[0]=False
            small[labels[(guard[t:y+464]>0)|(seeds[t:y+464]>0)]]=False
            small[np.unique(labels[[0,-1]])]=False
            edited=np.zeros(n,bool)
            # A detached remnant may consist entirely of original wet cells.
            near=cv2.dilate((prior!=(block>0)).astype('u1'),np.ones((5,5),'u1'))
            edited[labels[near!=0]]=True
            block[(small&edited)[labels]]=1-value
    repair(old,newer)
    change=(old>0)!=newer
    assert not (change&guard.astype(bool)).any()
    print('Water cells changed',int(change.sum()),'under protected lines',0,flush=True)
    return newer

def distances(new,filename='upstream.bin'):
    field=np.memmap(z/'shore.raw','<i2','w+',shape=size)
    for y in range(0,size[0],400):
        t=max(0,y-304)
        m=new[t:y+704]
        dist=cv2.distanceTransform(m,cv2.DIST_L2,5)-cv2.distanceTransform(1-m,cv2.DIST_L2,5)
        smooth=cv2.GaussianBlur(np.clip(dist,-290,290),(9,9),1.1)
        band=np.where(m,np.maximum(.23,smooth),np.minimum(-.23,smooth))
        field[y:y+400]=np.rint(band[y-t:y-t+400]*8)
    field.flush()
    assert np.array_equal(field>0,new)
    np.packbits(new,axis=1,bitorder='little').tofile(z/filename)

if __name__=='__main__':
    old=load_old()
    seeds=profiles(old)
    seeds.tofile(z/'seeds.raw')
    wet=carve(old,seeds,protect())
    del old,seeds
    distances(wet)
