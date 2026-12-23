"""Independent transects through exported channel polygons and the final atlas."""
from common import *
from shapely.geometry import shape,LineString,Point
from shapely.affinity import affine_transform
from collections import Counter
from itertools import combinations
import rasterio,cv2,networkx as nx
import shapely as sh
folder=Path('build/m425')
out=folder/'public'
d=read(out/'national.json')
prior=read('build/m424/public/national.json')
with rasterio.open(out/'national.tif') as src:water=src.read(6)
faces={}
for f in read(out/'banks425.geojson')['features']:
    p=f['properties']
    poly=affine_transform(shape(f['geometry']),[26,0,0,-30,-1872,1500])
    assert poly.is_valid
    faces[p['river'],p['scale']]=poly
assert len(faces)==64
checks=['river\tfraction\t1x\t3x\traster\tlocal1\tlocal3\tstatus']
status=Counter()
for k,c in d['channels'].items():
    profile=c['profile']
    assert profile[0]<profile[1]<profile[2]
    line=LineString([p for t in c['parts'] for p in t['p']])
    radii=[]
    for i in range(1,60):
        t=i/60
        distance=line.length*t
        point=line.interpolate(distance)
        delta=np.subtract(line.interpolate(distance+.02).coords[0],line.interpolate(distance-.02).coords[0])
        normal=delta[::-1]*[-1,1]/np.linalg.norm(delta)
        center=np.array(point.coords[0])
        cross=LineString([center-25*normal,center+25*normal])
        def span(factor):
            result=cross.intersection(faces[k,factor])
            return next(z.length for z in sh.get_parts(result) if z.distance(point)<1e-7)
        base,wide=span(1),span(3)
        expect=np.interp(t,[0,.5,1],profile)
        samples=center+np.arange(-1600,1601)[:,None]*normal/64
        mask=water[tuple(ij(samples).T)]!=0
        def side(z):return np.argmin(np.r_[z,False])
        actual=(side(mask[1600:])+side(mask[1600::-1])-1)/64 if mask[1600] else 0
        result='ok'
        if abs(wide-3*base)>.125 or abs(base-expect)>.06:result='bend'
        # At sharp bends the normal may intersect the next reach. Also
        # measure the largest centred disk contained in each river face.
        local=[2*point.distance(faces[k,j].boundary) for j in [1,3]]
        radii.append([*local,abs(local[1]-3*local[0]),abs(local[1]-3*expect)])
        if abs(actual-wide)>.14:result+='+union' if actual>wide else '+bank'
        status[result]+=1
        checks.append(f'{k}\t{t:.5f}\t{base:.4f}\t{wide:.4f}\t{actual:.4f}\t{local[0]:.4f}\t{local[1]:.4f}\t{result}')
    medians=np.array([np.median(part,axis=0) for part in np.array_split(radii,3)])
    assert np.all(np.diff(medians[:,:2],axis=0)>0),(k,medians)
    assert np.all(np.median(radii,axis=0)[2:]<.125),(k,medians)
for a,b in [('yellowUp','yellow'),('hutuo','shared'),('zhang','shared')]:
    assert d['channels'][a]['profile'][-1]==d['channels'][b]['profile'][0]
(folder/'widths.tsv').write_text('\n'.join(checks)+'\n')
print('32 rivers x 59 normal sections, all results',sorted(status.items()))
print('4.24 vs 4.25 ports moved',sum(v['bank']!=prior['ports'][k]['bank'] for k,v in d['ports'].items()),'roads changed',sum(r['p']!=v['p'] for r,v in zip(prior['roads'],d['roads'])))
def network(data):
    return {k:LineString(v['p']) for k,v in data['paths'].items() if v['kind']=='sea'}
def conflicts(lines):
    n=0
    for a,b in combinations(lines.values(),2):
        c=a.intersection(b)
        if not c.is_empty and not (c.geom_type=='Point' and c.touches(a) and c.touches(b)):n+=1
    return n
before,after=map(network,[prior,d])
assert len((folder/'segments.tsv').read_text().splitlines())==len(before)+1
assert not conflicts(after)
usage=Counter(k for v in d['voyages'] for k,rev in v['parts'] if k in after)
g=nx.Graph()
for k,line in after.items():
    assert line.is_simple
    g.add_edge(*d['paths'][k]['nodes'])
    assert water[tuple(ij(sh.get_coordinates(sh.segmentize(line,.0125))).T)].min()==1
assert nx.is_tree(g)
for v,b in zip(d['voyages'],prior['voyages']):
    assert v['stops']==b['stops']
    for key in v['stops']:assert d['ports'][key]['position']==prior['ports'][key]['position']
print('Sea lines, plotted length, conflicting pairs, shared count')
for net,doc in [(before,prior),(after,d)]:
    reuse=Counter(k for v in doc['voyages'] for k,rev in v['parts'] if k in net)
    print(len(net),round(sum(l.length for l in net.values()),2),conflicts(net),sum(v>1 for v in reuse.values()))
off=cv2.distanceTransform((water==1).astype('u1'),cv2.DIST_L2,5)/8
def stats(doc):
    v=next(v for v in doc['voyages'] if v['id']=='kuaiji:jiaozhi:sea')
    path=LineString([q for k,r in v['parts'] for q in doc['paths'][k]['p'][::-1 if r else 1]])
    coords=sh.get_coordinates(sh.line_interpolate_point(path,np.arange(0,path.length,.25)))
    dist=off[tuple(ij(coords).T)]
    steps=np.diff(coords,axis=0)
    turns=np.abs(np.diff(np.unwrap(np.arctan2(steps[:,1],steps[:,0]))))
    return [round(float(x),2) for x in [*np.percentile(dist,[50,90]),np.degrees(max(turns)),path.length]]
print('Kuaiji-Jiaozhi on same water grid: median/P90 distance to land, max turn at .25, length',stats(prior),stats(d))
assert stats(d)[0]<stats(prior)[0]

# Reproject the distributed vector data onto the grid independently. No
# changes outside the channel polygons; omissions must be beside seats.
from rasterio.features import rasterize
with rasterio.open('build/m423/public/national.tif') as src:
    old=src.read(6)
    transform=src.transform
collection=read(out/'banks425.geojson')['features']
masks=[rasterize([f['geometry'] for f in collection if f['properties']['scale']==scale],out_shape=old.shape,transform=transform,dtype='uint8') for scale in [1,3]]
one,three=masks
assert not np.any(one>three)
add=(water>0)&(old==0)
assert not np.any(add&(three==0))
cut=(three>0)&(water==0)
from scipy.spatial import cKDTree
seats=list({tuple(v['xy']) for epoch in d['epochs'] for v in epoch['active'].values()})
closest=cKDTree(ij(seats)).query(np.argwhere(cut))[0]
print('Raster cells 1x, 3x, existing wet, protected, new, max cut-to-seat distance in cells',one.sum(),three.sum(),np.sum((three>0)&(old>0)),cut.sum(),add.sum(),round(float(max(closest)),2))
assert max(closest)<195
assert int(three.sum())==np.sum((three>0)&(old>0))+cut.sum()+add.sum()
