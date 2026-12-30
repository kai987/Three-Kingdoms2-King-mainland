"""Independent checks on the water raster and decoded game art at all scales."""
import csv,hashlib,io
from PIL import Image
from areas import *
assets=Path('game/assets/map-426')
rows=list(csv.DictReader((out/'assets.tsv').open(),delimiter='\t'))
observed=out if "--installed" in sys.argv else root
probes={r[0]:np.asarray(r[1:],float).reshape((2,2)) for r in list(csv.reader((observed/'probes.tsv').open(),delimiter='\t'))[1:]}
seasons=('spring','summer','autumn','winter')
keys={'eqc-'+str(n%14-2)+'-'+str(n//14-2) for n in map(int,(observed/'panels.txt').read_text().split())}|{'expanded','world'}
assert {(r['season'],r['panel']) for r in rows}=={(s,k) for s in seasons for k in keys}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def target(s,k):return assets/('' if s=='autumn' else s)/(k+'.webp')
def source(s,k):
    if k in keys and '--installed' not in sys.argv:return root/s/'tiles'/(k+'.webp')
    return target(s,k)
for r in rows:
    s,k=r['season'],r['panel']
    assert digest(source(s,k))==r['webp_sha256']
    assert digest(target(s,k)) in (r['previous_sha256'],r['webp_sha256'])
def water(pixels):
    red,green,blue=pixels.astype('i2').transpose(2,0,1)
    return ((blue>red+21)&(green>red+16)).astype('u1')
def detail(a,s):
    b=box(a)
    x,y=b.col_off*2,b.row_off*2
    right=x+2*b.width
    bottom=y+2*b.height
    mask=np.zeros((bottom-y,right-x),'u1')
    for j in range(y//2400,(bottom-1)//2400+1):
        for i in range(x//2496,(right-1)//2496+1):
            u,v=i*2496,j*2400
            l,t=max(x,u),max(y,v)
            rr,bb=min(right,u+2496),min(bottom,v+2400)
            with Image.open(source(s,f'eqc-{i-2}-{j-2}')) as im:
                assert im.size==(2498,2402)
                mask[t-y:bb-y,l-x:rr-x]=water(np.asarray(im)[t-v+1:bb-v+1,l-u+1:rr-u+1])
    return mask

checks=[['area','edition','view','width','height','joined','snap_px']]
def check(a,s,kind,mask,expected=True):
    scale=mask.shape[::-1]/np.array([box(a).width,box(a).height])
    n,labels=cv2.connectedComponents(mask,connectivity=4)
    snaps=[]
    def group(point):
        x,y=np.floor((point+.5)*scale).astype(int)
        delta=round(scale[0]*5)+2
        yy,xx=np.where(mask[y-delta:y+delta+1,x-delta:x+delta+1])
        dx,dy=xx-delta,yy-delta
        d=np.hypot(dx,dy)
        i=d.argmin()
        snaps.append(round(float(d[i]),2))
        return labels[y+dy[i],x+dx[i]]
    first,last=map(group,probes[a[0]])
    ok=bool(first==last)
    print(a[0],s,kind,ok,max(snaps))
    checks.append([a[0],s,kind,*mask.shape[::-1],int(ok),max(snaps)])
    assert ok==expected,(a[0],s,kind)
    if expected:
        for key,points in controls[a[0]].items():
            for p in points:
                assert group(np.array(p[:2]))==last,(s,kind,key,p)
controls=json.loads(Path('tools/map-554/channels.json').read_text())
for a in areas:
    check(a,'5.48','GIS',read(prior/'water.tif',a),False)
    check(a,'5.54','GIS',read(out/'water.tif',a))
# Verify external sea via a distant ocean cell too, outside the test windows.
with rasterio.open(out/'water.tif') as f:wet=f.read(1)
cv2.floodFill(wet,None,(519,10800),2,flags=4)
for a in areas:
    for pt in probes[a[0]]:
        x,y=(pix(a[1])+pt).astype(int)
        assert wet[y,x]==2,(a[0],x,y)
print('All eight endpoints reach the external ocean, including both Patna samples')
del wet
for season in seasons:
    for a in areas:check(a,season,'detail',detail(a,season))
    for k in ('expanded','world'):
        offset=np.array([0,0] if k=='expanded' else [2496,2400])
        with Image.open(source(season,k)) as im:
            for a in areas:
                l,t=np.rint((pix(a[1])-offset)*3/8).astype(int)
                rr,b=np.rint((pix(a[2])-offset)*3/8).astype(int)
                check(a,season,k,water(np.asarray(im.crop((l,t,rr,b)))))
receipt=io.StringIO()
csv.writer(receipt,delimiter='\t',lineterminator='\n').writerows(checks)
report=out/'water-checks.tsv'
if '--installed' in sys.argv:
    assert receipt.getvalue()==report.read_text(),'unexpected connectivity results'
else:
    report.write_text(receipt.getvalue())
if '--install' in sys.argv:
    import shutil
    for r in rows:
        s,k=r['season'],r['panel']
        dest=target(s,k)
        if digest(dest)==r['webp_sha256']:continue
        tmp=dest.with_suffix('.webp.tmp')
        shutil.copyfile(source(s,k),tmp)
        assert digest(tmp)==r['webp_sha256']
        tmp.replace(dest)
print('checked',len(checks)-1,'observations;',len(rows),'verified files')
