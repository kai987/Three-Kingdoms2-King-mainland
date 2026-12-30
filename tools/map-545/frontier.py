"""Refine a single labelled surface. No independent polygon distortion or noise."""
import sys,csv
import cv2
import shapely
from shapely.geometry import shape as geometry,mapping
from rasterio.features import shapes, rasterize
from rasterio.transform import Affine
from skimage.segmentation import watershed
from common import *
sys.path.insert(0,'game')
from build_world_chart import mainland_relief
cv2.setNumThreads(1)
chart,rim=baseline()
ids=list(chart['districts'])
old=unpack(chart['districts'],(900,936))
outer=unpack(rim['runs'])
soil=terrain()
sample=np.load('docs/verification/map-514/terrain.npz')
wet=sample['water'].copy()
wet[board]|=soil>=128
elev=np.maximum(0,sample['dem'].astype('f'))
main=mainland_relief(loadjs('game/map-geography.js','GameMapGeography'),old.shape)>0
c=openings()[12]
sites={s['id']:s for s in c['sites'][c['count']:]}
anchors={k:tuple(np.subtract(pin(v),(150,156))) for k,v in sites.items() if k in ids}
def topography():
    # Local topographic position at multiple scales, normalised separately in lowlands and mountains.
    z=nd.gaussian_filter(elev,.9)
    broad=nd.gaussian_filter(z,4.6)
    relief=np.sqrt(np.maximum(0,nd.gaussian_filter(z*z,4.6)-broad*broad))
    crest=np.clip((z-broad)/(relief+24),0,1.9)
    crest+=.75*np.clip((z-nd.gaussian_filter(z,1.9))/(relief*.5+12),0,1.5)
    # Penalise crossing watercourses as well as high ridges. No contour is generated at runtime.
    river=nd.gaussian_filter(wet.astype('f'),.75)
    barrier=crest+3.6*np.minimum(1,river*1.65)
    # Independent edge hit definition: within one grid cell of water or local ridge peak.
    ridge=(z>nd.gaussian_filter(z,3)+22)&((z==nd.maximum_filter(z,(1,5)))|(z==nd.maximum_filter(z,(5,1))))
    return barrier,nd.maximum_filter((ridge|wet).astype('u1'),3)>0

def edges(a):
    return nd.maximum_filter(a,footprint=nd.generate_binary_structure(2,1))!=nd.minimum_filter(a,footprint=nd.generate_binary_structure(2,1))

def extent(prior):
    # The sources put settlements on the seaboard, with an uncertain northern limit.
    # Include the mountain corridor east of Lake Khanka and the coastal slope south of it.
    # Soft search area only. The watershed selects the final boundary within it.
    region=np.zeros_like(prior)
    path=[(132.6,45.95),(133.43,45.50),(133.85,44.85),(134.45,44.21),
          (134.15,43.45),(133.35,43.22),(132.38,43.49),(131.55,43.76),(130.3,43.83),(130.8,45.45)]
    pts=[(x-156,y-150) for y,x in (point(*p) for p in path)]
    cv2.fillPoly(region,[np.asarray(pts,np.int32)],1)
    prior[(region>0)&(soil>0)&(prior==0)&~main]=ids.index('yilou')+1
    # The north Okjeo communities are represented by the existing Okjeo
    # node. Use the lower Tumen valley as a search belt, not a surveyed line.
    for key,polygon in [
        ('okjeo',[(129.33,42.12),(129.13,42.51),(129.57,42.83),(130.12,42.99),
                  (130.76,42.73),(130.77,42.38),(130.28,42.03)]),
        ('yilou',[(129.13,44.02),(129.47,43.28),(129.53,42.79),(130.08,42.63),
                  (130.63,42.53),(131.19,42.92),(132.22,43.47),(132.51,44.07)])]:
        region.fill(0)
        pts=[(x-156,y-150) for y,x in (point(*p) for p in polygon)]
        cv2.fillPoly(region,[np.asarray(pts,np.int32)],1)
        prior[(region>0)&(soil>0)&(prior==0)&~main]=ids.index(key)+1
    return prior

def refine(barrier):
    prior=extent(old.copy())
    shore=soil>0
    # Preserve playable islands, historic mainland seats, the rim seams and tiny archipelagoes.
    stable=(outer[board]>0)|main
    for t in openings():
        g=loadgrid(build/'before'/(t['key']+'.bin'))[board]
        stable|=(g>0)&(g<=t['count'])
    lock=nd.binary_dilation(stable,iterations=2)
    # The coastal slope must stay attached through the pass. Fix a seed inside
    # the new belt rather than leaving a disconnected line of coastal pixels.
    east=(prior!=old)
    lock|=nd.binary_erosion(east,iterations=4)&~nd.binary_dilation(edges(prior),iterations=4)
    lock|=nd.binary_dilation((~shore),iterations=1)&(prior==0)
    lock|=(prior>0)&(nd.binary_dilation(~shore))
    lock|=nd.binary_dilation(np.isin(prior,[i for i in range(1,len(ids)+1) if (prior==i).sum()<80]))
    # Small islands already use the entire physical coast. Keep the existing
    # inland limit on Sidiao, where a wider search moves it away from the ridge.
    lock|=nd.binary_dilation(prior==ids.index('sidiao')+1,iterations=4)
    for i,k in enumerate(ids,1):
        p=anchors[k]
        assert old[p]==i
        lock[p]=True
        y,x=point(*chart['sites'][k])
        lock[y-150,x-156]=True
    lock[115,576]=True
    # Variable search width is symmetric on each side of a shared border.
    sizes=np.bincount(prior.ravel())
    radius=np.clip(.217*np.sqrt(sizes),2,16)
    radius[0]=0
    border=edges(prior)
    distance,nearest=nd.distance_transform_edt(~border,return_indices=True)
    band=nd.maximum_filter(radius[prior],3)[tuple(nearest)]
    # Limit displacement at the narrow Saro basin and Wucha mountain pass.
    for k in ['saro','wucha']:
        close=nd.binary_dilation(prior==ids.index(k)+1,iterations=7)
        band[close]=np.minimum(2.5,band[close])
    field=barrier[board] - 2.9*(distance/np.maximum(1,band))**2
    band[nd.binary_dilation(east,iterations=5)]=4
    markers=prior.astype('i')+1
    markers[(distance<band)&~lock&shore]=0
    result=watershed(field,markers,connectivity=1).astype('u1')-1
    # Suppress one-cell sawteeth, with protected cells and centres immutable.
    for step in range(2):
        y,x=np.where(edges(result)&~lock&shore)
        nearby=np.pad(result,1,mode='edge')
        candidates=np.stack([nearby[y+j,x+i] for j in range(3) for i in range(3)])
        for i in np.unique(candidates):
            change=(candidates==i).sum(0)>=5
            result[y[change],x[change]]=i
    # Keep the original islands but no new detached patches.
    boxes=[]
    for i in range(1,len(ids)+1):
        y,x=np.where((result==i)|(old==i))
        boxes.append(np.s_[y.min():y.max()+1,x.min():x.max()+1])
    for step in range(12):
        broken=np.zeros_like(lock)
        for i,k in enumerate(ids,1):
            win=boxes[i-1]
            before,n=nd.label(old[win]==i)
            after,m=nd.label(result[win]==i)
            if m<=1:continue
            centre=tuple(anchors[k][j]-win[j].start for j in (0,1))
            keep={after[centre]}
            for j in range(1,n+1):
                if j==before[centre]:continue
                matches=after[before==j]
                if matches.any():keep.add(1+np.argmax(np.bincount(matches)[1:]))
            broken[win]|=(after>0)&~np.isin(after,list(keep))
        if not broken.any():break
        if (broken&lock).any():
            # Keep narrow isthmuses to locked coastal cells intact.
            patch=nd.binary_dilation(broken&lock,iterations=2+step)&(prior!=0)
            print('restored narrow joins',step,[ids[i-1] for i in np.unique(result[broken&lock])])
            result[patch]=prior[patch]
            continue
        index=nd.distance_transform_edt(broken,return_distances=False,return_indices=True)
        result[broken]=result[tuple(index[:,broken])]
    # Distinguish a real unclaimed hinterland (e.g. the Gobi) from a newly
    # enclosed seam. Grow across shared edges only, never jump across sea.
    full=loadgrid(build/'before'/(c['key']+'.bin'))
    background=(full>0)&((full<=c['count'])|(outer>0))
    def holes(layer):
        footprint=background.copy()
        footprint[board]|=layer>0
        return (nd.binary_fill_holes(footprint)&~footprint)[board]&shore
    historic=holes(old)
    void=holes(result)&~historic
    # A join can also narrow an old blank region until it forms a pinhole.
    parts,n=nd.label(holes(result))
    sizes=np.bincount(parts.ravel())
    void|=(parts>0)&(sizes[parts]<=50)&nd.binary_dilation(result>0,iterations=10)
    void&=~stable
    print('unassigned land at joins',void.sum())
    pending=void.copy()
    while pending.any():
        touch=pending&nd.binary_dilation(result>0)
        assert touch.any(),'Unreachable inland void'
        y,x=np.where(touch)
        yy=y[:,None]+np.array([0,-1,1,0])
        xx=x[:,None]+np.array([-1,0,0,1])
        # Equal-distance choices prefer the easier slope and avoid ridge crossings.
        labels=result[yy,xx]
        slope=np.abs(elev[board][yy,xx]-elev[board][y,x,None])
        score=np.where(labels==0,np.inf,barrier[board][yy,xx]+slope/100)
        result[touch]=labels[np.arange(len(y)),score.argmin(axis=1)]
        pending[touch]=False
    assert not (holes(result)&~historic).any()
    assert not ((result!=prior)&(lock|~shore)&~void).any()
    assert not ((result!=old)&(stable|~shore)).any()
    yi=result==ids.index('yilou')+1
    assert yi[tuple(np.subtract(point(131+50/60+45/3600,46+36/60+13/3600),(150,156)))]
    for k in ['buyeo','okjeo']:
        shared=nd.binary_dilation(yi)&(result==ids.index(k)+1)
        print('shared cells',k,shared.sum())
        assert shared.sum()>=4
    return result

def report(new,near):
    rows=[]
    totals=np.zeros((2,2),int)
    for k,s in sites.items():
        a=[];metrics=[]
        for step,layer in enumerate([old,new]):
            if k in ids:
                mask=np.pad(layer==ids.index(k)+1,((150,0),(156,0)))&(outer==0)
            else:mask=outer==list(rim['runs']).index(k)+1
            labels,n=nd.label(mask)
            assert mask[pin(s)],k
            edge=mask&~nd.binary_erosion(mask)
            hits=(edge&near).sum()
            if k in ids:totals[step]+=[hits,edge.sum()]
            a.append(mask)
            metrics.extend([mask.sum(),n,round(100*hits/edge.sum(),1)])
        delta=(a[0]!=a[1]).sum()
        rows.append([k,s['name'],delta,*metrics])
        if delta:print(*rows[-1])
        assert metrics[1]==metrics[4],(k,metrics)
        assert .65<metrics[3]/metrics[0]<(1.62 if k=='yilou' else 1.3),(k,metrics)
        if k=='yilou':
            assert metrics[5]>metrics[2]
            assert (a[1][board]&nd.binary_dilation(soil==0)).any()
    print('changed',sum(bool(r[2])for r in rows),'of',len(rows),'hits of edges',totals,totals[:,0]/totals[:,1])
    assert len(rows)==68 and totals[1,0]/totals[1,1]>totals[0,0]/totals[0,1]
    with (out/'frontier.tsv').open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows([['id','name','changed','old_cells','old_parts','old_near_pct','cells','parts','near_pct'],*rows])

def write(layer):
    # WGS84 cell-edge polygons are the authority. The game will sample their interiors.
    transform=Affine(1/13,0,72,0,-1/15,50)
    geoms={k:[]for k in ids}
    for obj,j in shapes(layer,mask=layer>0,transform=transform):
        g=shapely.set_precision(shapely.make_valid(geometry(obj)),1e-7)
        geoms[ids[int(j)-1]].extend(p for p in shapely.get_parts(g) if p.geom_type=='Polygon')
    features=[]
    for k,v in geoms.items():
        polygon=shapely.MultiPolygon(v)
        assert polygon.is_valid,k
        features.append(dict(type='Feature',properties=dict(id=k,name=sites[k]['name']),geometry=mapping(polygon)))
    actual=rasterize([(f['geometry'],i) for i,f in enumerate(features,1)],out_shape=layer.shape,transform=transform)
    assert np.array_equal(actual,layer)
    body=dict(type='FeatureCollection',name='terrain_districts',features=features)
    (build/'terrain-districts.geojson').write_text(json.dumps(body,ensure_ascii=False,separators=(',',':'))+'\n')
    layer.tofile(build/'expected.bin')
if __name__=='__main__':
    barrier,near=topography()
    new=refine(barrier)
    report(new,near)
    write(new)
