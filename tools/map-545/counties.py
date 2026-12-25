"""Pre-division county catchments. Infer only the local joins to attested parent commanderies."""
import csv
from collections import Counter
from skimage.graph import MCP_Geometric
from rasterio.features import shapes
from rasterio.transform import Affine
import shapely
from shapely.geometry import mapping,shape as geom
from history import guides
from common import *

sources={'ruyin':110,'nanxiang':112,'leling':112,'guangping':110,
         'leping':113,'shian':112,'dongguan':111}
rules=json.loads(Path('game/config/campaigns/commandery-history.json').read_text())['new_sites']
cat=openings()
ids,ref=guides()
source=db()
seats={k:source.execute('select ref_lon,ref_lat,epoch,seat from seats where key=? order by epoch limit 1',(k,)).fetchone() for k in rules}
dem=np.load('docs/verification/map-514/terrain.npz')
z=nd.gaussian_filter(np.maximum(dem['dem'].astype('f'),0),.9)
wet=dem['water']
# Select a compact catchment around the documentary control point, joined to its
# parent by the lowest-cost continuous route. The administrative sample is a soft guide.
def infer(k,grid,codes,sites):
    y,x=point(*seats[k][:2])
    a,b=y-19,x-19
    win=np.s_[a:a+39,b:b+39]
    g=grid[win]
    parent=rules[k]['parent']
    home=g==codes.index(parent)
    mark=(19,19)
    dist=nd.distance_transform_edt(~home)[mark]
    if not dist:return np.zeros(shape,bool)
    central=(ref[win]==ids.index(k)+1)
    hill=z[win]
    ridge=np.maximum(0,hill-nd.gaussian_filter(hill,2))
    cost=1+np.minimum(2,ridge/120)+1.15*wet[win]+.42*~central
    cost[(g==0)|(g>=len(codes))]=-1
    for site in sites:
        j,i=pin(site)
        if site['id']!=parent and a<=j<a+39 and b<=i<b+39:
            cost[max(j-a-1,0):j-a+2,max(i-b-1,0):i-b+2]=-1
    def travel(starts):
        return MCP_Geometric(cost,fully_connected=False).find_costs(starts)[0]
    d=travel([mark])
    h=travel(np.argwhere(home))
    width=min(3.5,1.9+dist*.18)
    mask=(d+h<h[mark]+width*2)|(d<width*1.4)
    assert not (mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any())
    assert mask[mark] and (mask&home).any()
    result=np.zeros(shape,bool)
    result[win]=mask&~home
    return result

def count(g,i):
    y,x=np.where(g==i)
    return nd.label(g[y.min():y.max()+1,x.min():x.max()+1]==i)[1]

def run():
    records=[]
    features={}
    log=[]
    for t in cat:
        key=t['key']
        g=loadgrid(build/'before'/(key+'.bin'))
        codes=['']+[s['id'] for s in t['sites'][:t['count']]]
        original=g.copy()
        for k,values in rules.items():
            parent=values['parent']
            if k in codes or parent not in codes or not seats[k]:continue
            lon,lat,start,seat=seats[k]
            here=point(lon,lat)
            p=codes.index(parent)
            initial=codes[g[here]]
            retired=k=='ruyin' and 26001<=t['epoch']<26601
            if (t['epoch']<start or retired) and k in sources and initial!=parent:
                take=infer(k,g,codes,t['sites'])
                before=g.copy()
                g[take]=p
                changes=set(before[take].tolist())
                # Include slivers cut off from their original centre by the new join.
                for code in sorted(changes):
                    parts,n=nd.label(g==code)
                    if n>count(before,code):
                        old,_=nd.label(before==code)
                        home=pin(t['sites'][code-1])
                        orphan=(g==code)&(old==old[home])&(parts!=parts[home])
                        assert orphan.sum()<35,(k,code,orphan.sum())
                        take|=orphan
                        g[orphan]=p
                for code in changes|{p}:
                    assert count(g,code)<=count(before,code),(k,codes[code])
                assert g[here]==p
                record=(k,tuple(sorted(codes[i] for i in changes)),tuple(encode(take[board])))
                features.setdefault(record,[]).append(t['epoch'])
            records.append([t['epoch'],k,seat,parent,initial,codes[g[here]],sources.get(k,'—')])
        for j,s in enumerate(t['sites'],1):assert g[pin(s)]==j
        log.append((t['epoch'],int((original!=g).sum())))
        g.tofile(build/('core'+key+'.bin'))
    items=[]
    for (k,donors,runs),epochs in features.items():
        mask=unpack({k:runs},(900,936))
        parts=[]
        for o,v in shapes(mask,mask=mask>0,transform=Affine(1/13,0,72,0,-1/15,50)):
            clean=shapely.set_precision(shapely.make_valid(geom(o)),1e-7)
            parts.extend(p for p in shapely.get_parts(clean) if p.geom_type=='Polygon')
        props=dict(id=k,parent=rules[k]['parent'],donors=list(donors),epochs=epochs,
                   seat=seats[k][3],citation='https://zh.wikisource.org/zh-hant/後漢書/卷'+str(sources[k]))
        items.append(dict(type='Feature',properties=props,geometry=mapping(shapely.MultiPolygon(parts))))
        print(k,donors,len(epochs),mask.sum())
    (build/'divisions.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=items),ensure_ascii=False,separators=(',',':'))+'\n')
    with (out/'counties.tsv').open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows([['epoch','future','seat','parent','before','after','volume'],*records])
    assert {r[1] for r in records if r[3]!=r[5]}=={'xihai'}
    print('cases',len(records),'adjusted',sum(r[4]!=r[5]for r in records),'remain',Counter(r[1]for r in records if r[3]!=r[5]))
    print(log)
if __name__=='__main__':run()
