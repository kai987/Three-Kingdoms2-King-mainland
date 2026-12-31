"""Carry the new dry area and title costs into the existing shared arc atlas."""
import csv
import subprocess
import shapely as sh
from terrain import read
from basin import (BASE, OUT, X,Y,W,H, SITE, Path, compact, json, np, rio, previous)

atlas=read('survey')
gis=read('gis-data')
rim=read('rim-districts')['sites']
path=Path('game/map-shores.js')
ed=json.loads(subprocess.check_output(['git','show',BASE+':'+str(path)]).decode().split('=',1)[1].strip(';\n'))
with rio.open(SITE) as ds:
    new=ds.read(1)
old=previous()
def coords(n):
    a=ed['arcs'].get(str(abs(n))) or atlas['arcs'][abs(n)-1]
    return (np.array(a).reshape(-1,2)/32)[::1 if n>0 else -1]

def shape(i):
    return ed['shapes'].get(str(i),atlas['shapes'][i])

def polygon(i):
    parts=[]
    for ring in shape(i)[0]:
        arcs=[coords(n) for n in ring]
        assert all(np.array_equal(a[-1],b[0]) for a,b in zip(arcs,arcs[1:]+arcs[:1]))
        parts.append(sh.Polygon(np.vstack(arcs)))
    return parts[0] if len(parts)==1 else sh.MultiPolygon(parts)

dy,dx=np.where(new!=old)
xs=X+(dx+.5)/8+1e-8
ys=Y+(dy+.5)/8+1e-9
weights=(old[dy,dx].astype(int)-new[dy,dx])*(111.195**2/(26*30*64))*np.cos(np.radians(50-ys/30))
# Map grid bins start at (-312,-300), including at odd window coordinates.
def water_cost(grid):
    r,c=8*((1-Y)%2),8*((1-X)%2)
    return grid[r:r+(H//2)*16,c:c+(W//2)*16].reshape(H//2,16,W//2,16)[:,0:4,:,0:4].sum(axis=(1,3))>=8
wet=water_cost(new)
j,k=np.where(wet!=water_cost(old))
index=((Y+300)//2+j)*1092+(X+312)//2+k
for key,v in [('wet',wet[j,k]),('dry',~wet[j,k])]:
    ed['surface'][key]=sorted((set(ed['surface'][key])-set(index))|set(index[v].tolist()))
(OUT/'surface.json').write_text(compact({'wet':index[wet[j,k]].tolist(),'dry':index[~wet[j,k]].tolist()})+'\n')
print('Changed title samples',len(index))
polys={}
delta={}
for i in sorted({i for sites in atlas['dates'].values() for i in sites.values()}):
    g=polys[i]=polygon(i)
    touched=sh.contains_xy(g,xs,ys)
    if touched.any():
        assert g.is_valid
        rings,a,runs=shape(i)
        changed=round(float(weights[touched].sum()))
        delta[i]=[a,a+changed]
        ed['shapes'][str(i)]=[rings,a+changed,runs]
rows=[]
for date,sites in atlas['dates'].items():
    uses={}
    for key,i in sites.items():
        for ring in shape(i)[0]:
            for n in ring:uses.setdefault(abs(n),[]).append((key,n))
        seat=gis['dates'][date]['sites'].get(key)
        point=seat[0] if seat else (np.array(rim[key])-[72,50])*[26,-30]
        assert polys[i].covers(sh.Point(point)),(date,key,point)
        if i in delta:
            x,y=np.floor((np.array(point)-[X,Y])*8).astype(int)
            if 0<=x<W*8 and 0<=y<H*8: assert not (new[y,x] and not old[y,x])
            rows.append([date,key,i,*delta[i]])
    assert all(len(v)==1 or (len(v)==2 and v[0][1]==-v[1][1]) for v in uses.values())
    assert any({k for k,n in v}=={'beihai','donglai'} for v in uses.values())
    assert shape(sites['hefei'])[1]<shape(sites['jiujiang'])[1]
print(len(atlas['dates']),'periods,',len(delta),'reweighted shapes')
with (OUT/'districts.tsv').open('w') as stream:
    csv.writer(stream,delimiter='\t',lineterminator='\n').writerows([['period','city','shape','prior_km2','current_km2']]+rows)
changes={k:v for k,v in ed['shapes'].items() if int(k) in delta}
(OUT/'shapes.json').write_text(compact(changes)+'\n')
path.write_text('// Dated interfaces with tools/court58/rivers.py and tools/river64/districts.py.\nglobalThis.GameShores='+compact(ed)+';\n')
