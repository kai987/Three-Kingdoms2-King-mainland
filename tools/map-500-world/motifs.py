"""Detect distinctive repeated motifs even across a sheet boundary.

Use independent grey, scale-space descriptors of the delivered WebPs,
not generator parameters or a hash of identical pixels. Coordinates below
are at 1/3 scale. A match needs geometric support from its neighbours.
"""
import csv, sys, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cv2 as cv
import numpy as np

cv.setNumThreads(1)
out = Path("build/m501")
stage = sys.argv[1]
sources = {"before":out/"game/assets/map-426","after":Path("build/m50w/tiles")}
root = sources.get(stage, out/stage)
if (root/"tiles").is_dir():
    root = root/"tiles"
wet = np.memmap("build/m50w/water.raw","u1","r",shape=(14400,14976))
keys = [(x,y) for y in range(12) for x in range(12)]
edges = [(a,(a[0]+dx,a[1]+dy)) for a in keys for dx,dy in [(0,0),(1,0),(0,1)]
         if (a[0]+dx,a[1]+dy) in keys]
def name(k):
    return "%s-%s"%k

def measure(k):
    x,y=k
    image=cv.imread(str(root/("eqc-"+name(k)+".webp")),cv.IMREAD_GRAYSCALE)
    assert image.shape==(2402,2498)
    im=cv.resize(image[1:-1,1:-1],(832,800),interpolation=cv.INTER_AREA)
    land=cv.resize(1-wet[y*1200:(y+1)*1200,x*1248:(x+1)*1248],(832,800),interpolation=cv.INTER_NEAREST)
    mag = cv.magnitude(cv.Sobel(im,cv.CV_32F,1,0),cv.Sobel(im,cv.CV_32F,0,1))
    points,desc=cv.SIFT_create(nfeatures=1100,contrastThreshold=.035).detectAndCompute(im,None)
    xy = np.array([p.pt for p in points],dtype=float).reshape(-1,2)
    xy += np.array([832*x,800*y])
    return xy,desc,int(land.sum()),int((mag*land).sum())

def matches(edge):
    ka,kb=edge
    a,x,*_=samples[ka]
    b,y,*_=samples[kb]
    if min(len(a),len(b))<4:
        return []
    self=ka==kb
    # SIFT sometimes gives several orientations to the same location.
    # Discard the zero-distance descriptor itself and nearby features.
    candidates = cv.BFMatcher(cv.NORM_L2).knnMatch(x,y,k=3 if self else 2)
    pairs=[]
    for row in candidates:
        good,other=row[1:] if self else row
        i,j=good.queryIdx,good.trainIdx
        if good.distance >= .81*other.distance or (self and i>=j):
            continue
        if ((a[i]-b[j])**2).sum()<44**2:
            continue
        pairs.append([*a[i],*b[j]])
    if len(pairs)<3:
        return []
    p=np.array(pairs)
    # A repeated shape produces a local cluster of similar displacement
    # vectors, allowing moderate rotation, shear and a 25% change of scale.
    u=p[:,None,:2]-p[None,:,:2]
    v=p[:,None,2:]-p[None,:,2:]
    length=np.linalg.norm(u,axis=2)
    consistent=(length>6)&(length<86)&(np.linalg.norm(u-v,axis=2)<3.0+.25*length)
    return p[consistent.sum(1)>=2].round(2).tolist()

def group(k):
    x,y=k
    if 4<=x<=6 and y<2:return "mobei"
    if 1<=x<=3 and 4<=y<=5:return "ganges"
    return "elsewhere"

with ThreadPoolExecutor(5) as pool:
    samples=dict(zip(keys,pool.map(measure,keys)))
    rows=list(pool.map(matches,edges))

with (out/(stage+"-pairs.tsv")).open("w") as f:
    wr=csv.writer(f,delimiter="\t",lineterminator="\n")
    wr.writerow(["a","b","supported","first supported example (world pixels / 3)"])
    for (a,b),pts in zip(edges,rows):
        wr.writerow([name(a),name(b),len(pts),pts[0] if pts else "-"])
# Count each end in the area where it occurs (including cross-border pairs).
counts={k:0 for k in keys}
for (a,b),pts in zip(edges,rows):
    counts[a]+=len(pts)
    counts[b]+=len(pts)
with (out/(stage+".tsv")).open("w") as f:
    wr=csv.writer(f,delimiter="\t",lineterminator="\n")
    wr.writerow(["tile","area","supported ends","descriptors","dry pixels","gradient sum"])
    for k in keys:
        xy,_,n,m=samples[k]
        wr.writerow([name(k),group(k),counts[k],len(xy),n,m])
areas={}
for area in ["mobei","ganges","elsewhere","world"]:
    ks=[k for k in keys if area=="world" or group(k)==area]
    total=sum(counts[k] for k in ks)
    grad=sum(samples[k][3]for k in ks)/sum(samples[k][2]for k in ks)
    areas[area]=dict(ends=total,gradient=round(grad,4))
    print(stage,area,areas[area],"highest",sorted([(counts[k],name(k))for k in ks],reverse=True)[:6])
(out/(stage+".json")).write_text(json.dumps(areas,indent=2)+"\n")
if stage=="after":
    ref=json.loads(Path("docs/verification/map-501/before.json").read_text())
    for area,ratio in [("mobei",.75),("ganges",.75),("world",.8)]:
        assert areas[area]["ends"]<=ratio*ref[area]["ends"],area
    assert areas["world"]["gradient"]>=.9*ref["world"]["gradient"]
