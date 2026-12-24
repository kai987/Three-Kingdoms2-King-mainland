"""Independent geometry, overlap and delivery checks against the frozen build."""
import csv, hashlib, math
from collections import Counter
from shapely.geometry import LineString
from survey import original, root, site, read, shape, np, cv2, pilots, json

def check_graph():
    ref = original()
    data = json.loads((root/"map-gis-data.js").read_text().split("GameGISData=")[1].strip()[:-1])
    for k in ("dates","works","paths","voyages","ports","aliases"):
        assert data[k]==ref[k],k
    old = np.memmap("build/m426/water.raw","u1","r",shape=shape)
    wet = np.memmap(root/"water.raw","u1","r",shape=shape)
    def dry(p,grid=wet):
        return grid[tuple((np.asarray(p)*8).astype(int).T[::-1])]!=1
    def samples(ps):
        q = np.array(ps)
        d = np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
        u = np.linspace(0,d[-1],math.ceil(128*d[-1])+2)
        return np.column_stack([np.interp(u,d,t) for t in q.T])
    seats = legs = 0
    unmatched = []
    for e,row in data["dates"].items():
        seats += len(row["sites"])
        legs += len(row["roads"])
        nodes = set()
        for i in row["roads"]:
            a,b,parts,pier = data["roads"][i]
            assert parts[0][1][0]==row["sites"][a][0]
            if pier:
                assert parts[-1][1][-1]==pier[0]
                assert np.allclose(pier,data["ports"][b][:2],rtol=0,atol=1e-5)
            else:
                assert parts[-1][1][-1]==row["sites"][b][0]
            nodes.update((a,b))
        for k,v in row["sites"].items():
            assert dry(v[0])
            if k not in nodes: unmatched.append([e,k])
    assert not unmatched and len(data["dates"])==30 and seats==5890
    assert len(data["roads"])==len(ref["roads"])==569
    print("Dates 30, unchanged seats",seats,"road activations",legs,"unpaired",unmatched)
    later = set(read("build/m420/public/atlas.json")["later"])|{"historical_canal_xin"}
    assert not wet[old==2].any()
    exceptions = []
    n = 0
    for key,(t,ps,event) in data["paths"].items():
        q = samples(ps)
        if event not in later:
            # The two unused Xin entrance stubs terminate in cells
            # reserved for this work. They are not permanent journeys.
            if dry(q).any():
                assert not any(key==k for v in data["voyages"] for k,_ in v["parts"]),key
                assert (old[tuple((q[dry(q)]*8).astype(int).T[::-1])]==2).all(),key
                exceptions.append(["future entrance",key,"xin"])
                continue
            n+=1
        else:
            exceptions.append(["event",key,event])
    for key,(bank,berth,_) in data["ports"].items():
        assert dry(bank) and dry(berth)==dry(berth,old),key
        if dry(berth):
            assert any(key in v["stops"] and v["group"]=="canal" for v in data["voyages"]),key
            exceptions.append(["event port",key,"canal"])
    for v in data["voyages"]:
        a,b = v["stops"]
        pos = data["ports"][a][1]
        for name,rev in v["parts"]:
            pts = data["paths"][name][1][::-1 if rev else 1]
            assert math.dist(pos,pts[0])<1e-5
            pos=pts[-1]
        assert math.dist(pos,data["ports"][b][1])<1e-5
    print("Unchanged ports",len(data["ports"]),"voyages",len(data["voyages"]),"paths",len(data["paths"]),"permanent wet",n)
    def check(parts):
        for i,(flag,ps) in enumerate(parts):
            if i: assert parts[i-1][1][-1]==ps[0]
            # Do not assign a grid boundary to both sides of the crossing.
            p = samples(ps)[1:-1]
            assert np.all(dry(p)==(not flag)),(ps[:2],flag)
    def points(parts):
        return LineString([v for _,p in parts for v in p])
    from survey import north_bank
    revised = north_bank(original())
    changed=spans=0
    for i,(a,b,parts,pier) in enumerate(data["roads"]):
        x,y,prev,dock = ref["roads"][i]
        assert (x,y,dock)==(a,b,pier)
        l0,l1 = points(prev),points(parts)
        if (a,b)==("hanzhong","jingzhao") and len(prev)==5:
            assert parts==revised[2] and not any(f for f,_ in parts)
            assert l1.is_simple and l1.length<l0.length
            assert all(y<505 for x,y in l1.coords if 925<=x<=940)
            print("Ziwu length",l0.length,"->",l1.length,"Han crossings 2 -> 0")
        else:
            assert abs(l0.length-l1.length)<1e-6 and l0.hausdorff_distance(l1)<1e-6
        check(parts)
        spans += sum(f for f,p in parts)
        changed+=int([ps for f,ps in parts if f]!=[ps for f,ps in prev if f])
    for (k,span,links),(k0,span0,links0) in zip(data["ferries"],ref["ferries"]):
        assert k==k0
        parts = [(0,links[0][::-1]),(1,span),(0,links[1])]
        check(parts)
        assert points(parts).hausdorff_distance(LineString(links0[0][::-1]+span0+links0[1]))<1e-6
    print("569 roads, changed wet spans on",changed,"roads,",spans,"intervals, 3 ferries. All other centerlines fixed.")
    catalogue=read(site/"rivers.json")
    audit=list(csv.DictReader(open("build/m500/widths.tsv"),delimiter="\t"))
    assert len(catalogue)==32 and len(audit)==32*61
    err=[]
    for k,r in catalogue.items():
        width=np.array(r["width"])
        q=np.array(r["p"])
        u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
        assert np.all(np.diff(width)>=0)
        for row in [r for r in audit if r["id"]==k]:
            t=int(row["step/60"])/60
            err.append(abs(np.interp(t*u[-1],u,width)-float(row["base"])*1.5))
        pts=samples(q)
        assert not np.any(dry(pts)&~dry(pts,old)),k
        if dry(pts).any():
            exceptions.append(["existing protected bank",k,round(dry(pts).sum()/128,4)])
    assert max(err)<.001 and len(err)==1952
    print("32 source courses, 1952 design widths, max abs error",max(err))
    with (root/"exceptions.tsv").open("w")as f:
        csv.writer(f,delimiter="\t",lineterminator="\n").writerows(exceptions)
    print(Counter(v[0]for v in exceptions))

def tiles():
    edges={}
    seen=set()
    sums=[]
    encoded=[]
    for y in range(12):
        for x in range(12):
            name=f"eqc-{x}-{y}"
            p=root/"raw"/(name+".rgb")
            a=np.fromfile(p,"u1").reshape(2402,2498,3)
            img=cv2.imread(str(root/"tiles"/(name+".webp")))
            assert img.shape==a.shape
            sums.append(hashlib.sha256(a).hexdigest()+"  "+str(p))
            for i in range(1,2402-128,128):
                for j in range(1,2498-128,128):
                    h=hashlib.sha256(a[i:i+128,j:j+128].tobytes()).digest()
                    assert h not in seen,(name,i,j)
                    seen.add(h)
            for side,idx,other in [("L",np.s_[:,:2],(x-1,y,"R")),("T",np.s_[:2],(x,y-1,"B"))]:
                if min(other[:2])<0:continue
                raw,dec=edges.pop(other)
                assert np.array_equal(a[idx],raw),(name,side)
                diff=cv2.absdiff(img[idx],dec)
                encoded.append([name,side,round(diff.mean(),4),int(np.percentile(diff,95))])
            for side,idx in [("R",np.s_[:,-2:]),("B",np.s_[-2:])]:
                edges[x,y,side]=a[idx].copy(),img[idx].copy()
    assert len(encoded)==264 and len(edges)==24
    print("144 tiles. 264 raw seams identical. Unique disjoint 128px blocks:",len(seen))
    print("WebP bleed mean / worst edge MAE",np.mean([e[2]for e in encoded]),max(v[2]for v in encoded))
    assert cv2.imread(str(root/"tiles/world.webp")).shape==(5400,5616,3)
    (root/"raw.sha256").write_text("\n".join(sums)+"\n")
    with (root/"seams.tsv").open("w")as f:
        csv.writer(f,delimiter="\t",lineterminator="\n").writerows(encoded)
    for name,(x,y) in pilots.items():
        ref=np.fromfile(root/(str(10+list(pilots).index(name))+".rgb"),"u1").reshape(1024,1536,3)
        region = np.empty_like(ref)
        for tx in range(x//156,(x+95)//156+1):
            for ty in range(y//150,(y+63)//150+1):
                a = np.memmap(root/"raw"/f"eqc-{tx}-{ty}.rgb","u1","r",shape=(2402,2498,3))
                col, row = tx*2496-x*16, ty*2400-y*16
                l,t,r,b = max(0,col),max(0,row),min(1536,col+2496),min(1024,row+2400)
                region[t:b,l:r] = a[1+t-row:1+b-row,1+l-col:1+r-col]
        changed=np.any(region[260:-260,260:-260]!=ref[260:-260,260:-260],axis=2).mean()
        if name=="mobei":
            assert changed==0
        else:
            assert changed>.95, "original farm panel reappeared"
        print(name,"pixels changed inside original panel",round(changed,5))
if __name__=="__main__":
    check_graph()
    tiles()
