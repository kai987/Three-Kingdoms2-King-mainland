"""Independent position, road, shipping, water and connectivity regression."""
import csv, json, sqlite3, subprocess
import numpy as np, cv2, fiona, shapely as sh
from shapely.geometry import shape,LineString
from rivers import gis,rim,z,out,load_old,origin,size,protect,repair
from collections import Counter
from pathlib import Path

old=load_old()
new=np.memmap(z/'shore.raw','<i2','r',shape=size)
def table(file,rows):
    with (out/file).open('w') as f:csv.writer(f,delimiter='\t',lineterminator='\n').writerows(rows)
def check_network():
    for file in ['game/map-gis-data.js','game/map-rim-data.js','game/map-rim-districts.js',
                 'source/remake/survey_march_data.py']:
        assert Path(file).read_bytes()==subprocess.check_output(['git','show','9c3be05c:'+file])
    c=sqlite3.connect(out/'world.gpkg')
    known={(d,k):(x,y) for d,k,x,y in c.execute('select epoch,site,x,y from district_index')}
    survey=json.loads(Path('build/m545/after/catalog.json').read_text())
    expected={(t['epoch'],p['id']):(p['x'],p['y']) for t in survey for p in t['sites']}
    assert known==expected and len(known)==6310
    rows=[['kind','id','section','samples','prior_wet','new_wet','changed_cells']]
    def test(kind,key,seq,pts):
        ps=np.array(pts)
        if len(ps)>1:ps=sh.get_coordinates(sh.segmentize(LineString(pts),.10))
        x,y=np.floor((ps+origin)*8).astype(int).T
        assert x.min()>=0 and x.max()<size[1] and y.min()>=0 and y.max()<size[0]
        a,b=old[y,x]>0,new[y,x]>0
        delta=np.count_nonzero(a!=b)
        rows.append([kind,key,seq,len(a),a.sum(),b.sum(),delta])
        assert not delta,(kind,key,seq,delta)
    for (day,k),p in known.items():test('seat',k,day,[p])
    for i,(_,_,parts,pier) in enumerate(gis['roads']):
        for j,(water,pts) in enumerate(parts):test('crossing' if water else 'land',i,j,pts)
        if pier:test('pier',i,0,pier)
    for key,(a,b,_) in gis['ports'].items():test('port',key,0,[a,b])
    for name,span,links in gis['ferries']:
        test('ferry',name,0,span)
        for j,ps in enumerate(links):test('approach',name,j,ps)
    for key,(mode,pts,event) in gis['paths'].items():test('conditional' if event else mode,key,0,pts)
    for v in gis['voyages']:
        assert all(k in gis['paths'] for k,_ in v['parts'])
        assert all(k in gis['ports'] for k in v['stops'])
    for key,_,ps,crossings in rim['routes']:
        prev=np.array(ps[0]);path=[prev]
        for p,q in zip(np.array(ps)[1:],np.array(ps)[2:]):
            end=(p+q)*.5
            path.extend([(1-t)**2*prev+2*t*(1-t)*p+t*t*end for t in np.linspace(0,1,129)[1:]])
            prev=end
        test('rim road',key,0,[*path,ps[-1]])
        for j,ends in enumerate(crossings):test('rim crossing',key,j,ends)
    table('network.tsv',rows)
    print('Matched water/land samples',sum(r[3] for r in rows[1:]),Counter(r[0] for r in rows[1:]))
    print('Roads',len(gis['roads']),'ports',len(gis['ports']),'ways',len(gis['paths']),'voyages',len(gis['voyages']))
    guard=protect()
    assert not np.any(((old>0)!=(new>0))&(guard!=0))
    print('Protected cells',int(guard.sum()),'changed',0)
    del guard
    repair(old,(new>0).astype('u1'),check=True)

def transects():
    with fiona.open('zip://build/m510/rivers_lake_centerlines.zip') as f:
        rivers={i:shape(f[i].geometry) for i in (689,589,542,89)}
    rows=[['waterway','sample','east_accepted','east_all','east_median','west_accepted','west_all','west_median','lower_accepted','lower_all','lower_median']]
    def measure(line,field):
        g=LineString(sh.get_coordinates(line)*[26,30])
        d=np.arange(.5,g.length,.5)
        def at(v):return sh.get_coordinates(sh.line_interpolate_point(g,v))
        xy=at(d)
        v=at(d+1)-at(d-1)
        normal=v[:,::-1]*[1,-1]/np.linalg.norm(v,axis=1)[:,None]
        q=np.arange(-10,10,.025)
        points=xy[:,None,:]+normal[:,None,:]*q[None,:,None]
        x,y=np.floor((points-[1560,1800])*[8,-8]).astype(int).transpose(2,0,1)
        mask=field[y,x]>0
        result=[]
        for pos,m in zip(xy,mask):
            cuts=np.flatnonzero(np.diff(np.r_[0,m,0])).reshape(-1,2)
            valid=[(max(a-400,400-b,0),a,b) for a,b in cuts if a and b<800]
            gap,l,r=min(valid,default=(900,0,0))
            result.append([*(pos/[26,30]),(r-l)*.025 if gap<120 else np.nan])
        return np.array(result).T
    for name,key,indices in [('Indus',689,[6]),('Chenab',589,[0,1]),('Sutlej',542,[2]),('Ravi',89,[1])]:
        for label,field in [('prior',old),('5.48',new)]:
            x,y,w=np.hstack([measure(rivers[key].geoms[i],field) for i in indices])
            row=[name,label]
            masks=[(x>=72.1)&(x<72.5),(x>=71.5)&(x<71.9)]
            if key==689:masks.append((y>25)&(y<28.5))
            for m in masks:
                r=w[m];valid=r[np.isfinite(r)]
                row.extend([len(valid),len(r),round(float(np.median(valid)),3)])
            if label=='5.48':
                assert row[7]>=.85*row[4]
                if key==689:assert row[10]>row[4]
            print(*row)
            rows.append(row)
    table('widths.tsv',rows)
    # Independently flood from the Arabian Sea. Validate all newly inferred
    # outlets and the two longest Indus reaches, including both sides of 72E.
    water=(new>0).astype('u1')
    cv2.floodFill(water,None,(519,10800),2,flags=8)
    with fiona.open(out/'world.gpkg',layer='tidal_reaches') as src:
        assert len(src)==16
        for r in src:
            x,y=np.floor((sh.get_coordinates(shape(r.geometry))[0]-[60,60])*[208,-240]).astype(int)
            assert water[y,x]==2,r.properties['river']
    count=0
    for line in rivers[689].geoms:
        if line.length<=1:continue
        xy=sh.get_coordinates(sh.segmentize(line,.01))
        x,y=np.floor((xy-[60,60])*[208,-240]).astype(int).T
        assert np.all(water[y,x]==2)
        count+=len(xy)
    print('Indus main reaches connected to ocean',count,'points')
    assert count>3000
    for label,field in [('prior',old),('5.48',new)]:
        x,y,w=measure(rivers[689].geoms[5],field)
        upper=np.nanmedian(w[(x>=75)&(x<78)])
        print('Indus upper 75–78E',label,round(float(upper),3))
        if label=='5.48':assert upper<rows[2][7]<rows[2][10]
if __name__=='__main__':
    transects()
    check_network()
