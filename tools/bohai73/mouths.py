"""Screen registered outlets on the installed grid. No edit to any other reach."""
import csv
import json
from math import ceil, dist, floor
from pathlib import Path
import subprocess
import numpy as np
import rasterio
from rasterio.features import shapes
from scipy.ndimage import distance_transform_edt
from shapely.geometry import LineString
import shapely as sh
from PIL import Image
import hydro
from remake.travel import kilometers

out = Path('docs/verification/bohai73')
rules = json.loads(Path('tools/map-556/mouths.json').read_bytes())
chart = json.loads(subprocess.check_output(['node','-e',"""
for(const k of ['gis-data','survey','zhouhu','coasts','shores','survey-view'])require('./game/map-'+k+'.js');
const d=GameSurveyView.bohai(GameGISData);
const painted={};
for(const [key,[mode,p]] of Object.entries(d.paths)){
 if(mode==='explore'&&!GameMapSurvey.mouths[key])continue;
 painted[key]=GameSurveyView.visibleReaches(new Set(),key,mode,p);
}
process.stdout.write(JSON.stringify({paths:d.paths,voyages:d.voyages,painted,mouths:GameMapSurvey.mouths}));
"""]))
paths = chart['paths']
with rasterio.open('docs/verification/map-554/water.tif') as src:
    mask = src.read(1)
    for correction in ('map-564/guangxin','punjab/punjab','estuary/delta','river64/rivers'):
        with rasterio.open('docs/verification/'+correction+'.tif') as patch:
            i,j = src.index(*patch.xy(0,0))
            mask[i:i+patch.height,j:j+patch.width] = patch.read(1)


def cell(p):
    return floor((p[1]+300)*8), floor((p[0]+312)*8)


def cells(ps):
    # Check all crossed intervals, including very short visits at corners.
    for a,b in zip(ps,ps[1:]):
        cuts={0.,1.}
        for x,y in zip(a,b):
            cuts.update((n/8-x)/(y-x) for n in range(floor(min(x,y)*8)+1,ceil(max(x,y)*8)))
        ts=sorted(cuts)
        for lo,hi in zip(ts,ts[1:]):
            if dist(a,b)*(hi-lo)>1e-7:
                yield cell([v+(w-v)*(lo+hi)/2 for v,w in zip(a,b)])


def ll(p):
    return p[0]/26+72,50-p[1]/30


def length(ps):
    return sum(kilometers(ll(a),ll(b)) for a,b in zip(ps,ps[1:]))


def screen(name,section,kind,ps):
    assert len(ps)>1
    grid=np.array(list(map(cell,ps)))
    y,x=grid.min(0)-96
    h,w=grid.max(0)+97
    margin=distance_transform_edt(mask[y:h,x:w])
    start,end=np.array(ps[0]),np.array(ps[-1])
    chord=np.linspace(start,end,len(ps))
    original=length(ps)
    best=original
    trial=0
    points=ps
    for step in range(21):
        fraction=step/20
        p=(np.array(ps)+(chord-ps)*fraction).tolist()
        p[0],p[-1]=ps[0],ps[-1]
        if step==20:p=[ps[0],ps[-1]]
        samples=list(cells(p))
        dry=sum(not mask[q] for q in samples)
        ring=min(margin[i-y,j-x] for i,j in samples)
        disconnected=any(i!=a and j!=b and not mask[a,j] and not mask[i,b]
                         for (i,j),(a,b) in zip(samples,samples[1:]))
        if not step:
            baseline=dry
            clearance=ring
        km=length(p)
        usable=not (dry or disconnected or baseline) and LineString(p).is_simple
        # Keep at least two cells of clearance, or the original clearance
        # on an already narrow reach. No claim about depth or navigability.
        if usable and ring>=min(2,clearance) and km<best:
            best,trial,points=km,step,p
        trials.append([name,section,kind,step*5,round(km,4),len(samples),dry,int(disconnected),round(ring,2)])
    if name!='珠江探索':
        tracks[name,section,kind,'route']=ps
        tracks[name,section,kind,'trial']=points
    rows.append([name,section,kind,round(original,4),baseline,round(best,4),trial*5,round(original-best,4),dry])
    return original,best,baseline,points


def split(key):
    ps=paths[key][1]
    reverse,i,x,y=chart['mouths'][key]
    a,b=ps[:i]+[[x,y]],[[x,y]]+ps[i:]
    return (b[::-1],a[::-1]) if reverse else (a,b)


def tsv(name,header,values):
    with (out/(name+'.tsv')).open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows([header.split(),*values])


trials,rows,summary,matched,tracks=[],[],[],{},{}
for rule in rules:
    name=rule['name']
    if 'cut' in rule:
        key=rule['cut']
        river,sea=split(key)
    elif name=='渤海南汊':
        key='941,165:992,184'
        river,sea=paths[key][1],paths['sea425:992,184:west'][1]
    else:
        assert name=='新河'
        key='118.72,39.7:xin-sea'
        river,sea=paths[key][1],paths['sea425:west:xin-sea'][1][::-1]
    matched[key]=name
    assert river[-1]==sea[0]
    sea_key={'渤海南汊':'sea425:992,184:west','新河':'sea425:west:xin-sea'}.get(name,key)
    sections=[(key,'river',river),(sea_key,'sea',sea)]
    if name=='新河':
        east='sea425:xin-sea:north'
        assert paths[east][1][0]==river[-1]
        screen('新河東側',east,'sea',paths[east][1])
        assert not any(key in dict(v['parts']) for v in chart['voyages'])
    for upstream in reversed(rule.get('whole',[])):
        ps=paths[upstream][1]
        if ps[-1]!=sections[0][2][0]:ps=ps[::-1]
        assert ps[-1]==sections[0][2][0]
        sections.insert(0,(upstream,'river',ps))
    values=[screen(name,*piece) for piece in sections]
    total=sum(v[0] for v in values)
    delta=total-sum(v[1] for v in values)
    joined=[p for _,_,_,pts in values for p in pts]
    bad=sum(v[2]for v in values)
    status=('baseline-dry' if bad else 'loop' if not LineString(joined).is_simple else
            'review' if delta>=1 and delta>=total*.03 else 'below-threshold')
    summary.append([name,round(total,4),round(total-delta,4),round(delta,4),round(100*delta/total,2),bad,status])
    print(*summary[-1])
    if name=='渤海南汊':
        assert not bad and abs(total-160.9001)<.001
        section=json.loads(Path('tools/bohai73/south.json').read_bytes())['gate']
        assert not any(not mask[q] for q in cells(section))
        assert all(min(mask[i-1:i+2,j-1:j+2].ravel())==0 for i,j in map(cell,section))
        assert list(cells(joined[::-1]))==list(cells(joined))[::-1]
        actual=river+sea[1:]
        assert list(cells(actual[::-1]))==list(cells(actual))[::-1]
# The 15 Pearl exploration entries use a separate gate. Check the river
# approach without treating a whole voyage across the sea as an estuary.
for k,cut in chart['mouths'].items():
    if k in matched or len(cut)==1:continue
    assert paths[k][0]=='explore' and '796,824' in k
    matched[k]='珠江探索'
    screen('珠江探索',k,'river',split(k)[0])
seen,unmatched=[],[]
for voyage in chart['voyages']:
    if voyage['group'] not in ('sea','explore'):continue
    crossings=[matched[k] for k,_ in voyage['parts'] if k in matched]
    seen.append([voyage['id'],voyage['group'],','.join(crossings) or 'no registered river crossing',*voyage['stops']])
    if not crossings:unmatched.append(voyage['id'])
print('sea and exploration',len(seen),'without registered crossing',len(unmatched))
tsv('services','service type mouths_or_reason from to',seen)
tsv('sections','mouth key mode km original_dry best_km blend_percent saving_km straight_dry',rows)
tsv('trials','mouth key mode blend_percent km intervals dry corner_gap clearance_cells',trials)


# Compare navigational tracks, exploratory alternatives and actual dashed
# lines separately. Signed sea lanes may contain extra shared vertices.
for (name,key,kind,variant),ps in list(tracks.items()):
    if variant!='route':continue
    pieces=[p for m,p in chart['painted'][key] if m==kind]
    assert len(pieces)==1,(name,key)
    painted=pieces[0]
    if painted[0]!=ps[0]:painted=painted[::-1]
    assert dist(painted[0],ps[0])<.001 and dist(painted[-1],ps[-1])<.001,(name,key)
    tracks[name,key,kind,'painted']=painted
traces={k:sh.get_coordinates(sh.segmentize(LineString(p),1/32)) for k,p in tracks.items()}
surfaces=[]
for k,p in tracks.items():
    samples=list(cells(p))
    surfaces.append([*k,'GIS',len(samples),sum(not mask[q] for q in samples)])
for season in hydro.SEASONS:
    base=hydro.TILES/('' if season=='autumn' else season)
    for label,x,y in [('world',0,0),('expanded',312,300)]:
        with Image.open(base/(label+'.webp')) as im:
            rgb=np.asarray(im)
            for k,p in traces.items():
                a,b=np.floor((p+[x,y])*3).astype(int).T
                dry=len(a)-int(hydro.wet(rgb[b,a,None,:]).sum())
                surfaces.append([*k,season+'-'+label,len(a),dry])
            del rgb
    tiles={}
    for k,p in traces.items():
        a,b=np.floor(p*16).astype(int).T
        dry=0
        for x,y in set(zip(a//2496,b//2400)):
            pick=(a//2496==x)&(b//2400==y)
            if (x,y) not in tiles:
                with Image.open(base/f'eqc-{x}-{y}.webp') as im:
                    tiles[x,y]=hydro.wet(np.asarray(im))
            dry+=int((tiles[x,y][b[pick]%2400+1,a[pick]%2496+1]==0).sum())
        surfaces.append([*k,season+'-detail',len(a),dry])
tsv('surfaces','mouth key mode geometry surface samples dry',surfaces)
for row in summary:
    name=row[0]
    if row[-1]=='baseline-dry':
        row[2:5]=['','','']
        continue
    assert not any(r[-1] for r in surfaces if r[0]==name and r[3]!='trial'), name
    if any(r[-1] for r in surfaces if r[0]==name and r[3]=='trial'):
        row[-1]='trial-rejected'
        print('Rejected by seasonal check', name)
tsv('mouths','mouth km candidate_km saving_km percent dry_intervals status',summary)

# A self-contained comparison on the same grid. A trial is only a
# geometric diagnostic. The green line is always the installed edition.
previous=json.loads(subprocess.check_output(['node','tools/bohai66/chart.cjs','--previous-south']))
atlas=[]
for name,km,trial,delta,percent,dry,status in sorted(summary,key=lambda r:r[0]!='渤海南汊'):
    def select(mode,variant):
        return [p for (n,k,m,v),p in tracks.items() if n==name and m==mode and v==variant]
    river,sea=select('river','route'),select('sea','route')
    chosen=name=='渤海南汊'
    if chosen:
        other=[previous['paths'][key][1] for key in ('941,165:992,184','sea425:992,184:west')]
        trial=round(sum(length(ps) for ps in other),4)
        assert abs(trial-171.3589)<.001
    else:
        other=[] if dry else select('river','trial')+select('sea','trial')
    points=np.vstack(river+sea+other)
    x,y=map(int,np.floor(points.min(0)-3))
    w,h=(np.ceil(points.max(0)+3).astype(int)-[x,y])
    a,b=cell([x,y])
    water=mask[a:a+8*h,b:b+8*w].astype('uint8')
    rings=[]
    for poly,_ in shapes(water,mask=water>0):
        for ring in poly['coordinates']:
            rings.append('M'+' '.join(f'{u/8:g},{v/8:g}' for u,v in ring)+'Z')
    def line(ls):
        return ''.join('M'+' '.join(f'{u-x:.4f},{v-y:.4f}' for u,v in ps) for ps in ls)
    gate=river[-1][-1]
    atlas.append(dict(name=name,km=km,trial=trial,status=status,width=int(w),height=int(h),
        water=''.join(rings),river=line(river),sea=line(sea),other=line(other),
        gate=[gate[0]-x,gate[1]-y],start=[river[0][0][0]-x,river[0][0][1]-y],
        end=[sea[-1][-1][0]-x,sea[-1][-1][1]-y]))
template=Path('tools/bohai73/comparison.html').read_text()
(out/'index.html').write_text(template.replace('__DATA__',json.dumps(atlas,separators=(',',':'),ensure_ascii=False)))
