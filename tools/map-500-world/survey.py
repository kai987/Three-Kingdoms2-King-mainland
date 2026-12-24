"""Adapt the artwork and the display spans, never the campaign graph."""
from pathlib import Path
import math, json, subprocess
import cv2
import numpy as np
import rasterio
from rasterio.features import rasterize

root = Path("build/m50w")
site = Path("build/m500/site")
shape = (14400,14976)
pilots = {"jiangling":(1018,554),"mobei":(800,10),"ganges":(305,687)}
baseline = "b22deddd6f59861a6559b5e6ee8c445efae80469"
cv2.setNumThreads(4)

def read(p):
    return json.loads(Path(p).read_text())

def original():
    source = subprocess.check_output(["git","show",baseline+":game/map-gis-data.js"])
    return json.loads(source.split(b"GameGISData=")[1].strip()[:-1])

def cell(p):
    x,y = p
    return int(8*x),int(8*y)

def mark(grid,p,width):
    cv2.polylines(grid,[(np.asarray(p)*8).astype("i4")],False,1,width)

def survey(data):
    old = np.memmap("build/m426/water.raw","u1","r",shape=shape)
    wet = (old==1).astype("u1")
    features = read(site/"banks500.geojson")["features"]
    with rasterio.open("build/m423/public/national.tif") as src:
        assert src.shape == (9600,9984)
        base = (src.read(6)==1).astype("u1")
        print("Unexpanded national water",base.sum())
        rasterize([(f["geometry"],1) for f in features],out=base,transform=src.transform)
        # The 4.26 survey includes protected headlands, mapped coast and event canals.
        wet[:9600,2496:12480] &= base
    print("Design surface",base.sum(),"cells. Removed",np.count_nonzero(old==1)-wet.sum())
    for name,(x,y) in pilots.items():
        buf = np.fromfile(site/(name+".mask"),"u1")
        local = np.unpackbits(buf,bitorder="little").reshape(512,2,768,2).sum((1,3))>=2
        wet[y*8:y*8+512,x*8:x*8+768] = local
    # Keep the original wet part of each fairway and pier, including earlier canals.
    keep = np.zeros(shape,"u1")
    for _,p,_ in data["paths"].values():
        mark(keep,p,5)
    for bank,berth,_ in data["ports"].values():
        mark(keep,[bank,berth],6)
    for _,r in read(site/"rivers.json").items():
        mark(keep,r["p"],1)
    delta = int(wet.sum())
    wet[(keep!=0)&(old==1)] = 1
    print("Restored fairway and pier cells",int(wet.sum())-delta)
    # A navigation segment may just graze a dry corner between survey
    # samples. Supercover every grid intersection of non-event paths.
    prior = int(wet.sum())
    later = set(read("build/m420/public/atlas.json")["later"])|{"historical_canal_xin"}
    for _,p,event in data["paths"].values():
        if event in later:
            continue
        for flag,section in split(p,wet):
            if flag:
                continue
            for l,r in zip(section,section[1:]):
                for u in np.linspace(.00001,.99999,2+math.ceil(40*math.dist(l,r))):
                    x,y = cell([i+(j-i)*u for i,j in zip(l,r)])
                    if old[y,x]!=2:
                        wet[y,x]=1
    print("Wet corner cells for through navigation",int(wet.sum())-prior)
    for e in data["dates"].values():
        for xy,*_ in e["sites"].values():
            x,y = cell(xy)
            wet[y,x] = 0
    for bank,berth,_ in data["ports"].values():
        for p in (bank,berth):
            x,y = cell(p)
            wet[y,x] = old[y,x]==1
    wet[old==2] = 0
    wet.tofile(root/"water.raw")
    print("Original / final world wet cells",np.count_nonzero(old==1),wet.sum())
    return wet

def split(points,wet):
    """Intersect each segment with the exact cell grid. Emit only changes of state."""
    parts = []
    for a,b in zip(points,points[1:]):
        if a==b:
            continue
        cuts = {0.,1.}
        for lo,hi in zip(a,b):
            if lo==hi:
                continue
            for k in range(math.floor(min(lo,hi)*8)+1,math.ceil(max(lo,hi)*8)):
                cuts.add((k/8-lo)/(hi-lo))
        cuts = sorted(cuts)
        def at(t):
            return [a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]
        for t,u in zip(cuts,cuts[1:]):
            if u-t<1e-11:
                continue
            x,y = cell(at((t+u)*.5))
            flag = int(wet[y,x])
            if not parts or flag!=parts[-1][0]:
                v = a if t==0 else [round(c,8) for c in at(t)]
                if parts and parts[-1][1][-1]!=v:
                    parts[-1][1].append(v)
                parts.append([flag,[v]])
        if parts[-1][1][-1]!=b:
            parts[-1][1].append(b)
    return parts

def north_bank(data):
    """Share the road to Yangxian. Beyond it, follow the dry shelf to Shiquan.

    The former Huangjin gorge waypoint forced two Han crossings. Leave both
    ends of the corridor and the actual ascent from the Chi valley intact.
    """
    through = next(r[2][0][1] for r in data["roads"] if r[:2]==["hanzhong","jingzhao"] and
                   len(r[2])==1 and any(922<x<924 and y<500 for x,y in r[2][0][1]))
    route = next(r for r in data["roads"] if r[:2]==["hanzhong","jingzhao"] and len(r[2])==5)
    onward = route[2][-1][1][2:]
    assert through[32]==[922.538674,499.203543] and onward[0]==[940.409767,504.03286]
    # Cubic Beziers in world units. Tangents agree at each interior join.
    link = [through[32]]
    for c1,c2,end in [
        ([923.68,498.68],[924.64,499.20],[925.49,499.88]),
        ([926.34,500.56],[927.13,501.08],[928.39,501.01]),
        ([929.65,500.94],[930.36,499.40],[932.32,499.05]),
        ([934.28,498.70],[935.53,499.72],[936.45,501.12]),
        ([937.37,502.52],[938.44,504.22],onward[0])]:
        start = np.array(link[-1])
        for t in np.arange(1,17)/16:
            v = 1-t
            link.append((v**3*start + 3*v*v*t*np.array(c1) + 3*v*t*t*np.array(c2)
                         + t**3*np.array(end)).round(6).tolist())
    route[2] = [[0,through[:32]+link+onward[1:]]]
    return route


def roads(data,wet):
    verge = np.zeros(shape,"u1")
    def track(parts):
        for flag,p in parts:
            if not flag:
                mark(verge,p,1)
    revised = north_bank(data)
    before = sum(f for r in original()["roads"] for f,_ in r[2])
    after = 0
    # Only invariant roads can clear the shared atlas. The SVG road-underlay
    # already follows the active seat, opened canal and visible port in each era.
    common = set.intersection(*(set(epoch["roads"]) for epoch in data["dates"].values()))
    permanent = {i for i in common if not data["roads"][i][3]}
    print("Fixed road beds",len(permanent),"scenario/port beds",len(data["roads"])-len(permanent))
    for i,road in enumerate(data["roads"]):
        p = [v for _,part in road[2] for v in part]
        road[2] = split(p,wet)
        after += sum(flag for flag,_ in road[2])
        if i in permanent:
            track(road[2])
    assert len(revised[2])==1 and revised[2][0][0]==0
    # Move each ferry landing to the new bank along its original track.
    for ferry in data["ferries"]:
        _,span,links = ferry
        parts = split(links[0][::-1]+span+links[1],wet)
        assert [flag for flag,_ in parts]==[0,1,0]
        ferry[1:] = [parts[1][1],[parts[0][1][::-1],parts[2][1]]]
        track(parts)
    print("Wet road intervals",before,"->",after)
    content = "// Generated by tools/map-500-world/survey.py\nglobalThis.GameGISData="
    (root/"map-gis-data.js").write_text(content+json.dumps(data,separators=(",",":"),ensure_ascii=False)+";\n")
    return verge

def distance(fields,wet):
    # Overlap exceeds the longest encoded distance. Distances in quarter pixels.
    dist = np.memmap(root/"shore.raw","<i2","w+",shape=shape)
    margin = np.memmap(root/"verge.raw","u1","w+",shape=shape)
    def edt(m):
        return cv2.distanceTransform(m,cv2.DIST_L2,5)
    for i in range(0,shape[0],600):
        start = max(0,i-304)
        band = slice(start,i+904)
        inner = slice(i-start,i-start+600)
        a = wet[band]
        d = edt(a)-edt(1-a)
        d = np.clip(d,-290,290)
        # Antialias the bank normal but do not flip any classified cell.
        s = cv2.GaussianBlur(d,(9,9),1.1)
        d = np.where(a,np.maximum(.23,s),np.minimum(-.23,s))
        dist[i:i+600] = np.rint(d[inner]*8)
        margin[i:i+600] = np.minimum(255,edt(1-fields[band])[inner]*8)

if __name__=="__main__":
    data = original()
    wet = survey(data)
    verge = roads(data,wet)
    distance(verge,wet)
