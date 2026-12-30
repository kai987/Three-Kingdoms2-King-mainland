"""Re-plan port approaches on a separate survey surface, never edit campaign assets."""
import gzip,json,sys
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator
from skimage.graph import MCP_Geometric
from evidence import sources,entry,seats,channels,berths,study
sys.path.insert(0,'tools/map-414')
from access import spacing,bank_cells,smooth,profile,spans,geo

base=Path('build/m414/public')
out=Path('build/m415/public')
out.mkdir(parents=True,exist_ok=True)
lanes=json.loads(Path('game/map-d22-412-data.js').read_text().split('=',1)[1].strip().rstrip(';'))['lanes']

def eq(ll):
    return np.round((np.array(ll)-[72,50])*[26,-30],6).tolist()

def model_river(wet,pixel,controls):
    # Restrict changes to the connected cross-section of the broad game river.
    # Taper inside the original banks, joining the original width at both ends.
    xy=pixel(eq(controls))
    f=PchipInterpolator(*xy.T)
    for x in range(int(xy[0,0])+1,int(xy[-1,0])):
        y=float(f(x+.5))
        spans_y=np.where(np.diff(np.r_[0,wet[:,x],0]))[0].reshape(-1,2)
        lo,hi=min(spans_y,key=lambda ij:abs((ij[0]+ij[1])/2-y))
        assert lo-3<=y<=hi+3,(x,y,lo,hi)
        mix=np.clip(min(x+.5-xy[0,0],xy[-1,0]-x-.5)/8,0,1)
        wet[lo:hi,x]=0
        # Cover the whole centreline within the column, including steep
        # diagonal steps where sampling only at the centre misses a corner.
        a,b=sorted([float(f(x)),float(f(x+1))])
        wet[min(int(a),round(lo*(1-mix)+(y-1)*mix)):max(int(b)+1,round(hi*(1-mix)+(y+1)*mix)),x]=1

def sheet(key):
    d=json.loads((base/(key+'.json')).read_text())
    origin=np.array(d['origin'])
    pixel=lambda line:(np.array(line)-origin)*8
    world=lambda line:np.round(np.array(line)/8+origin,6).tolist()
    raw=gzip.decompress((base/(key+'.bin')).read_bytes())
    n=d['height']*1248
    z=np.frombuffer(raw,'<i2',n).reshape(-1,1248).astype(float)
    slope=np.frombuffer(raw,'<u2',n,n*2).reshape(-1,1248)*.1
    wet=np.frombuffer(raw[-n:],'u1').reshape(-1,1248).copy()
    if key=='han':
        for controls in channels.values():model_river(wet,pixel,controls)
    (out/(key+'.bin')).write_bytes(gzip.compress(raw+wet.tobytes(),mtime=0))
    bank=nd.distance_transform_edt(1-wet)
    depth=nd.distance_transform_edt(wet)
    metric=spacing(origin[1],len(z))
    cost=1+.18*slope+.018*slope**2+np.clip((z-nd.gaussian_filter(z,5))/38,0,5)+2*np.exp(-bank/2)
    cost[bank<=1.45]+=4
    cost[wet>0]=np.inf
    used=np.zeros_like(wet,bool)
    for trunk in d['routes']:
        if key=='han' and {trunk['from'],trunk['to']}&seats.keys():continue
        used[tuple(pixel(trunk['points']).astype(int)[:,::-1].T)]=True
    cost[used]*=.57
    features=[]
    sites=[]
    def add(kind,phase,xy,**props):
        features.append(dict(type='Feature',properties=dict(id=code,name=row['name'],kind=kind,phase=phase,
            evidence=row['evidence'],location=row['location'],refs=','.join(row['refs']),
            decision=row['action'],**props),geometry=dict(type='Point' if np.ndim(xy)==1 else 'LineString',coordinates=geo(xy))))
    for old in d['ports']:
        city=old['from']
        code='qinghe-west' if old['id']=='qinghe@863,224' else city
        town=d['towns'][city]
        row=dict(id=code,name=old['name'],city=town['name'],kind=old['kind'],registry=old['id'],**entry(code))
        src=pixel(eq(seats[city]) if city in seats else town['xy'])
        berth=pixel(eq(berths[city]) if city in berths else old['points'][-1])
        assert not wet[tuple(src.astype(int)[::-1])] and wet[tuple(berth.astype(int)[::-1])],code
        # Preserve the common exit and bridge, where present, then solve from the split.
        prefix=pixel(old['shared']) if old['shared'] and city not in seats else src[None,:]
        start=prefix[-1].astype(int)[::-1]
        cells=bank_cells(berth,src,wet,depth)
        box=np.array([start,*cells])
        lo=np.maximum(0,box.min(0)-70)
        hi=np.minimum(wet.shape,box.max(0)+71)
        solver=MCP_Geometric(cost[lo[0]:hi[0],lo[1]:hi[1]])
        goals=np.array(cells)-lo
        totals,_=solver.find_costs([start-lo],goals)
        scores=totals[tuple(goals.T)]+2.8*np.linalg.norm(np.array(cells)[:,::-1]+.5-berth,axis=1)
        assert np.isfinite(scores.min()),code
        path=[tuple(pt) for pt in np.array(solver.traceback(goals[scores.argmin()]))+lo]
        anchors={path[0]:prefix[-1],path[-1]:np.array(path[-1][::-1])+.5}
        leg=smooth(path,set(anchors),anchors,wet,bank) if len(path)>1 else prefix[-1:]
        pier,=spans(np.array([berth,leg[-1]]),wet)
        land=np.vstack([prefix[:-1],leg,pier[-1]])
        # Ease the divergence beyond the shared road. Keep pier, trunk,
        # bridge and city anchors fixed. Reject even a single wet sliver.
        if len(leg)>7:
            bend=nd.gaussian_filter1d(leg,min(5,len(leg)/7),axis=0,mode='nearest')
            bend[[0,-1]]=leg[[0,-1]]
            for weight in [1,.5,.25]:
                trial=leg+(bend-leg)*weight
                if (np.linalg.norm(trial-leg,axis=1).max()<=1.6 and
                    not list(spans(trial,wet)) and (bank[tuple(trial[1:-1].astype(int)[:,::-1].T)]>=1).all()):
                    land=np.vstack([prefix[:-1],trial,pier[-1]])
                    break
        crosses=[world(p) for p in spans(land,wet)]
        assert len(crosses)==len(old['crossings']),(code,len(crosses))
        row['old']=dict(road=old['points'][:len(old['points'])-len(old['pier'])+1],
                        pier=old['pier'],km=old['km'],profile=old['profile'],mean=old['mean'],
                        bridges=[c['points'] for c in old['crossings']])
        row['new']=dict(road=world(land),pier=world(pier[::-1]),bridges=crosses,**profile(land,z,slope,metric))
        if city in channels:
            controls=np.array(channels[city])
            xs=np.unique(np.r_[np.linspace(controls[0,0],controls[-1,0],150),controls[:,0]])
            row['channel']=eq(np.column_stack([xs,PchipInterpolator(*controls.T)(xs)]))
            add('han_course','proposal',row['channel'])
        if code=='jinan':
            row['channel']=eq(study['ji']['coords'])
            add('ji_study','proposal',row['channel'])
        if code=='qinghe-west':
            upper=lanes['836,249:863,224']
            cut=np.linalg.norm(np.array(upper)-eq(study['zhang']['coords'][0]),axis=1).argmin()
            row['gap']=upper[:cut+1]
            row['water']=[lanes['812,277:836,249'],upper[cut:]+lanes['863,224:941,165'][1:]]
            add('unverified_link','uncertain_208',row['gap'],navigable_208='unknown')
            for reach in row['water']:add('study_reach','reference',reach,navigable_208='unknown')
        for phase in ['old','new']:
            r=row[phase]
            add('city',phase,r['road'][0],town=row['city'])
            add('port',phase,r['pier'][-1],type=row['kind'])
            add('landing',phase,r['pier'][0])
            add('approach',phase,r['road'],km=r['km'])
            add('pier',phase,r['pier'])
            for c in r['bridges']:add('bridge',phase,c)
        sites.append(row)
        print(code,old['km'],'->',row['new']['km'],'km',len(crosses),'bridges',
              'berth',geo(world(berth)),'bank',geo(world(land[-1])),flush=True)
    for code,ends in d['holds'].items():
        anchor=eq(study[code]['coords'])
        row=dict(id=code,name=study[code]['title'].split('与')[0],kind='ferry',ends=ends,anchor=anchor,**entry(code))
        assert len(list(spans(pixel(ends),wet)))==1
        add('ferry','old',ends)
        add('ferry','new',ends)
        add('ferry_centre','study',anchor)
        print(code,'retained',geo(anchor))
        sites.append(row)
    catalog={c:sources[c] for c in sorted({c for site in sites for c in site['refs']})}
    info={k:d[k] for k in ['key','origin','width','height','notice']}
    info.update(sites=sites,sources=catalog,roads=[r['points'] for r in d['routes']])
    def save(ext,obj):
        (out/(key+'.'+ext)).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
    save('json',info)
    save('geojson',dict(type='FeatureCollection',features=features,sources=catalog))
if __name__=='__main__':
    for key in ['han','d22']:sheet(key)
