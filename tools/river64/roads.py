"""Re-cut only roads touching changed water. Land Zhending and the Hejian quay on dry ground."""
import sys, subprocess, math
import shapely as sh
from basin import OUT,BASE,X,Y,W,H,SITE,compact,rio,Path,json
sys.path.insert(0,'tools/punjab')
from derive import split

path=Path('game/map-gis-data.js')
header,body=subprocess.check_output(['git','show',BASE+':'+str(path)]).decode().split('GameGISData=')
gis=json.loads(body.rstrip(';\n'))
with rio.open('docs/verification/map-554/water.tif') as f, rio.open(SITE) as t:
    wet=f.read(1,window=rio.windows.Window(312*8,300*8,1250*8,1100*8))
    wet[Y*8:(Y+H)*8,X*8:(X+W)*8]=t.read(1)
rows=[]
# The 279 seat of Zhending was 0.6 units inside the original river.
# Follow its existing southern approach just beyond the bank.
site=gis['dates']['27911']['sites']['changshan']
old=site[0]
assert old==[1105,356.4]
site[0]=[1104.94,357.36]
assert not wet[int(site[0][1]*8),int(site[0][0]*8)]
for j,(a,b,legs,pier) in enumerate(gis['roads']):
    pts=[p for _,ps in legs for p in ps]
    if not sh.LineString(pts).intersects(sh.box(X,Y,X+W,Y+H)):
        continue
    if b=='hejian@855,166':
        # The old landing is covered by the Lu canal after 238. End
        # at the last dry bend common to the two shorelines instead.
        bank=[1134.0625,359.25]
        bend=pts.index([1134.0625,359.1875])
        pts=pts[:bend+1]+[bank]
        gis['ports'][b][0]=pier[0]=bank
        assert sh.Point(bank).distance(sh.Point(1131.43223,360.28037))>2.8
    if old in (pts[0],pts[-1]):
        assert j in (319,320,321,322,347)
        rev=pts[0]!=old
        if rev:pts.reverse()
        # Stop on the same south approach, or fan out to the existing
        # west and north access roads from the new city centre.
        if j==322:
            # The road to Zhongshan and Dai–Taiyuan already converge
            # on the north shore. Share their south bank and ferry too.
            _,_,shared,_=gis['roads'][32]
            assert shared[3][0]==1 and shared[2][1][-2] in pts
            pts=[site[0],[1105,357.56],shared[4][1][1]]+shared[3][1][::-1]+pts[pts.index(shared[2][1][-2]):]
        else:
            pts=[site[0]]+pts[3 if j==320 else 4:]
        if rev:pts.reverse()
    parts=split(pts,wet)
    if len(parts)==len(legs) and all(math.dist(p[0],q[0])<1e-6 and math.dist(p[-1],q[-1])<1e-6 for (_,p),(_,q) in zip(parts,legs)):
        continue
    assert sh.LineString(pts).hausdorff_distance(sh.LineString([p for _,ps in parts for p in ps]))<1e-7
    print(j,a,b,pier,len(legs),len(parts),[round(sh.LineString(p).length,3) for flag,p in parts if flag])
    assert parts[0][0]==parts[-1][0]==0
    gis['roads'][j][2]=parts
    rows.append(dict(index=j,source=a,target=b,before=len(legs)//2,crossings=[[p[0],p[-1]] for flag,p in parts if flag]))
(OUT/'crossings.json').write_text(compact(rows)+'\n')
path.write_text(header+'GameGISData='+compact(gis)+';\n')

fort=Path('game/map-fort-sites.js')
prior=subprocess.check_output(['git','show',BASE+':'+str(fort)]).decode()
assert prior.count('changshan:1105,356.4')==1
fort.write_text(prior.replace('changshan:1105,356.4','changshan:1104.94,357.36'))
