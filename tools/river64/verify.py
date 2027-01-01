"""Audit the installed water against the control, with no build-time renderer imports."""
import csv
import io
import subprocess
from hashlib import sha256
from PIL import Image
import shapely as sh
import hydro
from terrain import read
from basin import (X,Y,W,H,SITE,BASE,OUT,WORK,Path,compact,json,axes,affine_transform,
                   previous,rio,cv2,np)

def prior(path):
    return subprocess.check_output(['git','show',BASE+':'+str(path)])
def dump(name,header,rows):
    with (OUT/(name+'.tsv')).open('w') as stream:
        csv.writer(stream,delimiter='\t',lineterminator='\n').writerows([header.split()]+rows)

def manifests():
    assets=[]
    seams=[]
    for season in hydro.SEASONS:
        tiles=[]
        for panel in ('eqc-6-2','eqc-7-2','world','expanded'):
            path=hydro.TILES/('' if season=='autumn' else season)/(panel+'.webp')
            raw=WORK/season/(panel+'.rgb')
            assets.append([season,panel,sha256(prior(path)).hexdigest(),sha256(path.read_bytes()).hexdigest(),
                           sha256(raw.read_bytes()).hexdigest() if raw.exists() else '-',path.stat().st_size])
            if not raw.exists(): continue
            def rgb(p):
                return np.fromfile(p,'u1').reshape(2402,2498,3)
            im=rgb(raw)
            control=rgb(WORK/'control'/season/raw.name)
            tiles.append(im)
            for side,a in [('north',np.s_[:2]),('south',np.s_[-2:]),('outer',np.s_[:,:2] if len(tiles)==1 else np.s_[:,-2:])]:
                assert np.array_equal(im[a],control[a]),(panel,side)
                seams.append([season,panel,side,im[a].size//3,0])
        assert np.array_equal(tiles[0][:,-2:],tiles[1][:,:2])
        seams.append([season,'eqc-6-2','eqc-7-2',2402*2,0])
    dump('seams','season panel side pixels mismatches',seams)
    dump('assets','season panel previous_sha256 webp_sha256 raw_sha256 bytes',assets)

def unchanged(gis):
    # Confirm there is no hidden reroute, changed work date or berth move.
    base=json.loads(prior('game/map-gis-data.js').decode().split('GameGISData=')[1].rstrip(';\n'))
    assert set(base)==set(gis)
    assert {k for k in base if gis[k]!=base[k]}=={'dates','ports','roads'}
    base['dates']['27911']['sites']['changshan'][0]=[1104.94,357.36]
    assert gis['dates']==base['dates']
    base['ports']['hejian@855,166'][0]=[1134.0625,359.25]
    assert gis['ports']==base['ports']
    assert len(gis['roads'])==len(base['roads'])==569
    changed={r['index'] for r in json.loads((OUT/'crossings.json').read_text())}
    assert changed=={i for i,v in enumerate(gis['roads']) if v!=base['roads'][i]}
    for i in changed:
        a,b,legs,pier=gis['roads'][i]
        c,d,prior_legs,prior_pier=base['roads'][i]
        assert (a,b)==(c,d)
        if i==374:
            assert pier[-1]==prior_pier[-1] and pier[0]==legs[-1][1][-1]
        else:
            assert pier==prior_pier
        if i not in (319,320,321,322,347,374):
            def path(parts):return sh.LineString([p for _,ps in parts for p in ps])
            assert path(legs).hausdorff_distance(path(prior_legs))<1e-7
    print('Unchanged voyage geometry, berths, graph and dates. Recut roads:',len(changed))

def voyages(gis):
    south='941,165:992,184'
    north=['941,165:956,135','956,135:993,155']
    reg=gis['voyages']
    trips=[v for v in reg if v['group']=='sea' and 'bohai' in (v['from'],v['to'])]
    explore=[v for v in reg if 'bohai@992,184' in v['stops']]
    assert not any(south in dict(v['parts']) for v in reg)
    assert len(trips)==10 and all(all(k in dict(v['parts']) for k in north) for v in trips)
    assert len(explore)==17 and all(v['group']=='explore' for v in explore)
    assert all('bohai@941,165' in v['stops'] for v in trips)
    mouth=read('survey')['mouths']
    info=dict(regular=trips,exploration=explore,northGate=mouth[north[-1]],southLink=south,
              southPoints=len(gis['paths'][south][1]),southLinkVoyages=0,
              ports={k:v for k,v in gis['ports'].items() if k.startswith('bohai@')})
    (OUT/'routes.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
    print('Ordinary sea, exploration, southern link',len(trips),len(explore),0)

# A local window has both headwaters, the Changting confluence and both
# Bohai gates. Use the same red/green/blue thresholds as river-oil/hydro.py.
WIDTH=144
def layers():
    with rio.open('docs/verification/map-554/water.tif') as f:
        src=f.read(1,window=rio.windows.Window((X+312)*8,(Y+300)*8,WIDTH*8,H*8))
    new=src.copy()
    with rio.open(SITE) as f:
        new[:,:W*8]=f.read(1)
    yield 'GIS',8,src,new
    for season in hydro.SEASONS:
        root=hydro.TILES/('' if season=='autumn' else season)
        def window(key,x,y,w,h):
            path=root/(key+'.webp')
            for source in (io.BytesIO(prior(path)),path):
                with Image.open(source) as im:
                    yield hydro.wet(np.asarray(im.crop((x,y,x+w,y+h))))
        for key,u,v in [('world',0,0),('expanded',312,300)]:
            yield season+'-'+key,3,*window(key,(X+u)*3,(Y+v)*3,WIDTH*3,H*3)
        split=7*156-X
        west=window('eqc-6-2',(X-6*156)*16+1,(Y-300)*16+1,split*16,H*16)
        east=window('eqc-7-2',1,(Y-300)*16+1,(WIDTH-split)*16,H*16)
        yield season+'-detail',16,*(np.hstack(pair) for pair in zip(west,east))

def ports(gis):
    """Measure displayed pins, including the correct canal banks after completion."""
    src=Path('game/map-gis.js').read_text()
    override=json.loads(src.split('const canalLandings=')[1].split(';')[0])
    # A construction channel is 1.85 units wide (the shader uses a radius
    # of 1.85*8 pixels at 16 pixels/unit). Union its footprint before
    # measuring either shore, so a berth inside a junction cannot pass.
    cells=rio.Affine(1/8,0,X,0,1/8,Y)
    from rasterio.features import shapes
    from shapely.geometry import shape
    with rio.open(SITE) as f:
        mask=f.read(1)
    natural=sh.union_all([shape(g).buffer(0) for g,v in shapes(mask,mask=mask>0,transform=cells)])
    works={}
    for key,(_,date,tags) in gis['works'].items():
        for tag in tags:
            line=sh.LineString(gis['paths'][tag][1])
            if line.intersects(sh.box(X,Y,X+W,Y+H)):
                works[tag]=(date,line.buffer(.925,quad_segs=64))
    results=[]
    for k,(anchor,berth,_) in gis['ports'].items():
        if not (X<anchor[0]<X+W and Y<anchor[1]<Y+H):continue
        xy=override.get(k,anchor)
        opening=next((date for tag,(date,g) in works.items() if k.split('@')[1] in tag.split(':')),None)
        for date in [opening or [0,0],[279,11]]:
            water=sh.union_all([natural]+[g for t,g in works.values() if t<=date])
            dist=sh.Point(xy).distance(water.boundary)
            assert xy!=berth and dist<=.125,(k,dist)
            results.append([k,*date,*xy,round(dist,6)])
    assert len(results)==24
    dump('ports','key year month x y bank_distance',results)

def measure(gis):
    reaches={k['key']:affine_transform(line,[26,0,0,-30,-1872,1500]) for k,line in axes()}
    # Inspect each outlet independently. The ocean station for the south
    # branch lies east of the survey's exploration berth.
    for k in ['941,165:992,184','941,165:956,135','956,135:993,155','831,198:879,168','863,224:941,165','879,168:956,135']:
        reaches[k]=sh.LineString(gis['paths'][k][1])
    south=reaches['941,165:992,184']
    bay=gis['paths'].get('sea425:992,184:west')
    if bay:
        points=bay[1]
        assert tuple(points[0])==south.coords[-1]
        end=next(i for i,p in enumerate(points) if p[0]>=1188)
        reaches['south-sea']=sh.LineString(points[:end+1])
    else:
        reaches['south-sea']=sh.LineString([south.coords[-1],(1188,336.1875)])
    rows=[]
    widths=[]
    local=[]
    for layer,scale,old,new in layers():
        # No jumping to neighbours or across a diagonal on the way to the sea.
        grids=[cv2.connectedComponents(m,connectivity=4)[1] for m in [old,new]]
        sea=[g[int((336.1875-Y)*scale),int((1188-X)*scale)] for g in grids]
        assert min(sea)>0
        for key,l in reaches.items():
            p=sh.get_coordinates(sh.segmentize(l,1/16))
            x,y=np.floor((p-[X,Y])*scale).astype(int).T
            check=[int((g[y,x]!=c).sum()) for g,c in zip(grids,sea)]
            lost=int(((grids[0][y,x]==sea[0])&(grids[1][y,x]!=sea[1])).sum())
            rows.append([layer,key,len(p),*check,lost])
            # Restrict each trace to a narrow corridor around this exact
            # branch, so an alternative route cannot conceal a local gap.
            left,top=x.min()-2,y.min()-2
            window=np.s_[top:y.max()+3,left:x.max()+3]
            u,v=x-left,y-top
            strip=np.zeros_like(new[window])
            strip[v,u]=1
            strip=cv2.dilate(strip,np.ones((3,3),'u1'))
            counts=[]
            for image in (old,new):
                labels=cv2.connectedComponents(strip & image[window],connectivity=4)[1][v,u]
                counts.append(len(set(labels)-{0}))
            local.append([layer,key,*counts])
            assert counts[1]==1,(layer,key,counts)
            if check[1]:print('Check',rows[-1])
            if key.split('-')[0] not in ('hutuo','zhang'):continue
            # Cross-sections every half unit. Exclude the end caps and
            # confluences with adjacent reaches only by a fixed end margin.
            stations=np.arange(2,l.length-2,.5)
            def xy(t):return sh.get_coordinates(sh.line_interpolate_point(l,t))
            d=xy(stations+.75)-xy(stations-.75)
            normal=d[:,::-1]*[-1,1]/np.linalg.norm(d,axis=1)[:,None]
            sample=xy(stations)[:,None,:]+normal[:,None,:]*np.arange(-128,129)[None,:,None]/32
            i,j=np.floor((sample.reshape(-1,2)-[X,Y])*scale).astype(int).T
            def median(m):
                a=m[j,i].reshape(len(stations),257)
                span=np.cumprod(a[:,128:],axis=1).sum(axis=1)+np.cumprod(a[:,128::-1],axis=1).sum(axis=1)
                return round(float(np.median((span.astype(float)-1)/32)),3)
            widths.append([layer,key,len(stations),median(old),median(new)])
    dump('local','view reach prior_components current_components',local)
    dump('channels','view reach samples prior_off_sea current_off_sea lost',rows)
    dump('widths','view reach profiles prior_median current_median',widths)
    assert all(row[-1]==0 and row[-2]==0 for row in rows)
    assert all(row[-1]<row[-2] for row in widths)

if __name__=='__main__':
    gis=read('gis-data')
    unchanged(gis)
    voyages(gis)
    ports(gis)
    manifests()
    measure(gis)
