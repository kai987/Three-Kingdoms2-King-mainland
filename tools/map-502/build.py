"""Publish the game survey, without reinterpreting river widths from screen pixels."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import shutil
import fiona
import numpy as np
import rasterio
from shapely.geometry import LineString, Point
from common import pack, read, save
from national_export import export

work = Path('build/m502')
out = work/'staging'
national = Path('build/m425/public')
world = Path('build/m426/public')
art = Path('build/m500/site')
survey = Path('build/m50w')
game = Path('game/map-gis-data.js')
luan = read(art/'luan-base.json')
shape = (14400,14976)
old = np.memmap(world.parent/'water.raw','u1','r',shape=shape)
wet = np.memmap(survey/'water.raw','u1','r',shape=shape)
height = np.memmap(world.parent/'height.raw','<i2','r',shape=shape)
slope = np.memmap(world.parent/'slope.raw','<u2','r',shape=shape)


def digest(file):
    with open(file,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def banks():
    # The same vector polygons were rasterised for Map 5.0. Keep the 1x controls.
    collection = read(national/'banks425.geojson')
    faces = [f for f in collection['features'] if f['properties']['scale']==1]
    for f in faces:
        if f['properties']['river']=='luan':
            f['geometry']=luan['geometry']
    design = read(art/'banks500.geojson')['features']
    scales = {f['properties']['ratio'] for f in design}
    assert len(scales)==1
    ratio = scales.pop()
    for f in design:
        prop = f['properties']
        prop.update(river=prop['id'],scale=ratio)
        faces.append(f)
    collection['features'] = faces
    save(out/'banks.geojson',collection)
    return ratio, {f['properties']['river']:f['geometry']['coordinates'] for f in design}


def hydro(info,faces):
    doc = read(national/'water208.json')
    doc['survey'] = info
    geo = read(national/'water208.geojson')
    props = {f['properties']['id']:f['properties'] for f in geo['features']}
    ratio = info['ratio']
    for item in doc['items']:
        if not item.get('profile'):
            continue
        key = item['id']
        if key=='luan':
            item['profile']=luan['profile']
            item['faces']['1']=luan['geometry']['coordinates']
            item['note']+=' 5.04 按地区河流单独定图宽，保留现代参考断面，非汉代实测河宽。'
            props[key]['note']=item['note']
            for row,base in zip(item['widths'],item['profile'],strict=True):
                row['base']=base
        item['faces'] = {'1':item['faces']['1'],str(ratio):faces[key]}
        item['multiplier'] = ratio
        for row,base in zip(item['widths'],item['profile'],strict=True):
            assert row['base']==base
            row['relative'] = round(base*ratio,7)
        props[key].update(scale=ratio,widths=json.dumps(item['widths'],separators=(',',':')))
    save(out/'water208.json',doc)
    save(out/'water208.geojson',geo)
    # GPKG 4.25 used an integer column for scale, which truncates 1.5.
    path = national/'water208.gpkg'
    with fiona.Env(OGR_CURRENT_DATE='2024-01-01T00:00:00.000Z'):
        for key in fiona.listlayers(path):
            with fiona.open(path,layer=key) as src:
                schema=src.schema.copy()
                if key=='river':
                    schema['properties']['scale']='float'
                with fiona.open(out/path.name,'w',driver='GPKG',crs=src.crs,layer=key,schema=schema) as dst:
                    if key=='river':
                        dst.writerecords(dict(geometry=f['geometry'],properties=f['properties'])
                            for f in geo['features'] if f['properties']['kind']=='river')
                    else:
                        dst.writerecords(src)


def raster(doc):
    # Preserve the future Xin canal as an event cell. It is dry at game start.
    field = np.where(old==2,2,wet).astype('u1')
    base = Path('build/m423/public/national.tif')
    shutil.copyfile(base,out/base.name)
    core = field[:9600,2496:12480]
    with rasterio.open(out/base.name,'r+') as ds:
        prior = ds.read(6)
        for _,window in ds.block_windows(6):
            sl = window.toslices()
            if not np.array_equal(core[sl],prior[sl]):
                ds.write(core[sl],6,window=window)
    added = np.zeros(shape,'u1')
    added[:9600,2496:12480]=(core==1)&(prior!=1)
    changes = []
    fields = [np.memmap(world.parent/(name+'.raw'),dtype,'r',shape=shape)
              for name,dtype in [('height','<i2'),('slope','<u2'),('relief','<u2'),('form','u1'),('shade','u1')]]
    for key,box in [('world',[0,0,1872,1800]),('overview',[312,0,1248,1200])]+[
            (k,v['bounds']) for k,v in doc['tiles'].items()]:
        scale = 8 if key in ('world','overview') else 1
        x,y,w,h = [i*8 for i in box]
        sl = np.s_[y+scale//2:y+h:scale,x+scale//2:x+w:scale]
        pack(out/(key+'.bin'),[a[sl] for a in fields+[field]])
        if added[sl].any():
            changes.append(key)
            pack(out/('added-'+key+'.bin'),[np.packbits(added[sl])])
    print('Full sheets',len(doc['tiles']),'added water vs 4.23',int(added.sum()),'event cells',int((field==2).sum()))
    return changes


def metrics(points):
    q=np.asarray(points)
    lat=np.radians(50-q[:-1,1]/30)
    delta=np.diff(q,axis=0)
    return round(float(np.hypot(delta[:,0]*4.28*np.cos(lat),delta[:,1]*3.7).sum()),1)


def ferries(doc,graph):
    for key,span,links in graph['ferries']:
        record=doc['studies'][key]
        record.update(ends=[span[0],span[-1]],track424=span,km=metrics(span),
                      action='沿实机渡线重新量取两岸及接路，津头为规划位置。')
        for link,p in zip(record['links'],links,strict=True):
            line=LineString(p)
            ids=tuple((np.asarray([line.interpolate(t,normalized=True).coords[0]
                for t in np.linspace(0,1,len(link['profile']))])*8).astype(int).T[::-1])
            gradients=slope[ids]/10
            link.update(points=p,km=metrics(p),profile=height[ids].tolist(),
                        mean=round(float(gradients.mean()),2),steep=round(float(gradients.max()),2))


def ziwu(doc,graph):
    i,r=next((i,r) for i,r in enumerate(doc['roads']) if r['id']=='hanzhong:jingzhao:ziwu')
    [(flag,points)]=graph['roads'][i][2]
    assert not flag
    # Keep the original gazetteer points in priorControls. Only the route
    # guides move to the nearest point on the corrected centreline.
    line=LineString(points)
    r['controls']=[[name,list(line.interpolate(line.project(Point(p))).coords[0])]
                   for name,p in r['controls']]
    q=np.asarray(points)
    distance=np.r_[0,np.hypot(*np.diff(q,axis=0).T).cumsum()]
    u=np.linspace(0,distance[-1],int(distance[-1]*32)+2)
    pts=np.column_stack([np.interp(u,distance,v) for v in q.T])
    ids=tuple((pts[:,::-1]*8).astype(int).T)
    z=height[ids]
    r.update(p=points,km=metrics(pts),profile=z[np.linspace(0,len(z)-1,72).astype(int)].tolist(),
             mean=round(float(slope[ids].mean()/10),1),peak=int(z.max()),method='5.04',
             reason='汉中至洋县共用傥骆道西段，沿汉水北岸东至石泉，经池河北上，翻越秦岭后由子午峪出山。',
             caveat='汉魏旧道据沿汉水经洋县、石泉的记载推拟。北岸取线为游戏简化，未据此断定古道无渡。')
    r['pass']=pts[z.argmax()].round(6).tolist()


def crossings(doc,graph):
    # Match by overlap along each original road, never by ordinal: an island
    # can split one approach into two or remove a former crossing entirely.
    registry={}
    lookup={}
    unused=[]
    new=[]
    serial=max(int(k[4:]) for k in doc['fords'])
    def track_key(p):
        path=tuple(map(tuple,p))
        return min(path,path[::-1])
    usage=Counter(track_key(p) for _,_,parts,_ in graph['roads'][:len(doc['roads'])]
                  for flag,p in parts if flag)
    for i,r in enumerate(doc['roads']):
        start,end,parts,pier=graph['roads'][i]
        assert (start,end)==(r['src'],r['dst'])
        previous=r['cross']
        line=LineString(r['p'])
        def limits(p):
            return sorted(line.project(Point(q)) for q in [p[0],p[-1]])
        ranges=[(idx,*limits(c['p'])) for idx,c in enumerate(previous) if not c.get('event')]
        seen=set()
        current=[]
        for flag,p in parts:
            if not flag:
                continue
            lo,hi=limits(p)
            score,j=max(((min(hi,b)-max(lo,a),j) for j,a,b in ranges),default=(0,-1))
            if score>1e-7:
                seen.add(j)
                c=previous[j].copy()
            else:
                new.append([i,len(current)])
                c={'kind':'过水待核'}
            ends=[p[0],p[-1]]
            c['p']=ends
            c['track']=p
            prev=c.pop('ford',None)
            token=track_key(p)
            if prev or (score<=1e-7 and usage[token]>1):
                # A newly exposed shared crossing gets one planning marker,
                # without inventing a historical name or independent evidence.
                if token not in lookup:
                    key=prev
                    if key is None or key in registry:
                        serial+=1
                        key='ford'+str(serial)
                    lookup[token]=key
                    record=doc['fords'].get(prev,dict(evidence='图上推定',location='待核',refs=['DEM']))
                    registry[key]=dict(record,id=key,name=('津口 ' if prev else '共用过水点 ')+key[4:],
                        source=[i,len(current)],ends=ends,track=p,members=[],
                        reason='按实机水陆交界设置两岸接点。编号用于接路规划，实际古津位置待考。')
                c['ford']=lookup[token]
                registry[c['ford']]['members'].append([i,len(current)])
            current.append(c)
        unused.extend([i,j,previous[j]] for j,_,_ in ranges if j not in seen)
        r['cross']=current+[c for c in previous if c.get('event')]
    doc['fords']=registry
    for e in doc['epochs']:
        live=set()
        reserved=set()
        for idx in e['roads']:
            r=doc['roads'][idx]
            dates=doc['ports'][r['dst']].get('dates') if r.get('pier') else None
            future=dates and all(tuple(doc['canals'][k]['opens'])>divmod(e['date'],100) for k in dates)
            (reserved if future else live).update(c['ford'] for c in r['cross'] if 'ford' in c)
        e.update(fords=sorted(live),reservedFords=sorted(reserved-live))
    return dict(retired=unused,unmatched=new)


def verified_graph():
    """Only symbol placement metadata may differ from the 5.04 network."""
    raw=game.read_bytes()
    baseline=(survey/game.name).read_bytes()
    def decode(source):
        return json.loads(source.split(b'GameGISData=')[1].strip()[:-1])
    if raw==baseline:
        return '5.04',decode(raw)
    assert raw==Path('build/m506/map-gis-data.js').read_bytes()
    graph,ref=decode(raw),decode(baseline)
    for k,e in graph['dates'].items():
        for town,record in e['sites'].items():
            ref['dates'][k]['sites'][town][3]=record[3]
    assert ref==graph
    return '5.06',graph


def build():
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    version,graph=verified_graph()
    factor,faces=banks()
    info=dict(version=version,ratio=factor,water=digest(survey/'water.raw'),
              game=digest(game),overview=digest(Path('game/assets/map-426/world.webp')))
    hydro(info,faces)
    full=read(world/'world.json')
    changes=raster(full)
    for key,doc in [('national',read(national/'national.json')),('world',full)]:
        doc['survey']=info
        doc['changedSheets']=[k for k in changes if k in doc['tiles'] or k==('world' if key=='world' else 'overview')]
        for k,c in doc['channels'].items():
            if k=='luan':
                c['profile']=luan['profile']
                for t,base in zip(c['parts'],c['profile'],strict=True):
                    t['base']=base
            c['multiplier']=factor
            for t in c['parts']:
                t['width']=round(t['base']*factor,7)
        ferries(doc,graph)
        ziwu(doc,graph)
        report=crossings(doc,graph)
        print(key,len(doc['fords']),'fords', {k:len(v) for k,v in report.items()})
        save(work/(key+'-audit.json'),report)
        save(out/(key+'.json'),doc)
        export(doc,out/(key+'.gpkg'))
    save(out/'survey.json',info)


if __name__=='__main__':
    build()
