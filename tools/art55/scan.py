"""Freeze art54 and rank every flagged pair for side-by-side visual inspection."""
from pathlib import Path
import hashlib,json,sys,subprocess
import cv2,numpy as np
sys.path.insert(0,'tools/turn25')
import alignment,scan as faces
b=Path('build/art55')
d=Path('docs/verification/art55')
rev='27127766e05fbad13e9f64b56c950c134c5dbd9f'
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
base=read(d.parent/'art37/base.json')
src=read(d.parent/'art54/audit.json')['review']
# Same numerical interior measurement as art38, no modified picture is saved.
def interior(path, a):
    """Sample numeric intensities in eye-relative coordinates. No image output."""
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    left, right = a[11:13], a[13:15]
    span = right - left
    cross = np.array([-span[1], span[0]])
    y, x = np.mgrid[-.29:.82:35j, -.57:.57:37j]
    # Centre the lower part on the mouth, not on the beard or cap.
    origin = (left + right) / 2
    mid = (a[17:19] + a[19:21]) / 2
    shift = np.dot(mid-origin, span) / np.dot(span, span)
    p = (origin + (x + shift * np.clip(y/.76, 0, 1))[..., None] * span +
         y[..., None] * cross) * len(image)
    val = cv2.remap(image, p.astype(np.float32), None, cv2.INTER_LINEAR).astype(np.float32)
    mask = (abs(x) < .57 - .3 * np.maximum(0, y-.13)) & (y < .8)
    val = cv2.GaussianBlur(val, (3,3), .75) - cv2.GaussianBlur(val, (0,0), 4.0)
    val[~mask] = 0
    return val / np.linalg.norm(val)


def main():
    (b/"old").mkdir(exist_ok=True,parents=True)
    faces.known.clear()
    prior=read(d/'scan.json')['cards'] if (d/'scan.json').exists() else None
    cards=[]; vectors=[]; local=[]
    for n,r in base.items():
        i=int(n)
        old=b/'old'/f'{i}.webp'
        if not old.exists():
            current=Path('game')/r['path']
            if not prior or sha(current)==prior[i][0]:old.write_bytes(current.read_bytes())
            else:old.write_bytes(subprocess.check_output(['git','show',rev+':'+str(current)]))
        h=sha(old)
        if prior:assert h==prior[i][0]
        pp=Path('build/art54/poses')/(h+'.json')
        vp=Path('build/art54/vectors')/(h+'.npy')
        if '--cache' in sys.argv and pp.exists() and vp.exists():
            pose=read(pp);v=np.load(vp)
        else:
            assert faces.score(old)[0] is not None
            pose=faces.known[h]
            v=alignment.feature(old,{'sha':h,'pose':pose})
        a=alignment.aligned(pose)
        local.append(interior(old,a));vectors.append(v)
        size=min(1.,max((a[13]-a[11])*1.97,(a[10]-a[6])*1.62))
        x=np.clip((a[3]+a[5]-size)*.5,0,1-size)
        y=np.clip(a[6]-size*.354,0,1-size)
        cards.append([h,*[round(float(z),6) for z in [x,y,size,a[0]]]])
    assert len(src)==2776 and len(set((i,j) for i,j,_ in src))==2776
    pairs=[]
    for n,(i,j,orig) in enumerate(src,1):
        assert base[str(i)]['key']!=base[str(j)]['key']
        assert abs(float(vectors[i]@vectors[j])-orig)<.000006
        t=max(np.sum(local[i]*view) for view in [local[j],local[j][:,::-1]])
        pairs.append([n,i,j,orig,round(float(t),5)])
    pairs.sort(key=lambda z:(-z[4],-z[3],z[0]))
    dst=d/'scan.json'
    result={'rev':rev,'cards':cards,'pairs':pairs}
    if prior:assert read(dst)==result
    else:dst.write_text(json.dumps(result,separators=(',',':'))+'\n')
    np.save(b/'matrix.npy',np.stack(vectors))
    print('Verified',len(pairs),'pairs',len({i for t in pairs for i in t[1:3]}),'images')
if __name__=='__main__':
    try:main()
    finally:faces.model.detector.close()
