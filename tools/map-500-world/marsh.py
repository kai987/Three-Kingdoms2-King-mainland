"""Classify visually minor water bodies. No change to the hydrograph."""
from survey import *
wet = np.memmap(root/"water.raw","u1","r",shape=shape)
# Declutter isolated, unlabelled shallow pools as in the approved pilot.
for grid,name,limit in [(wet,"marsh",690),(1-wet,"islet",190)]:
    count,labels,stats,_ = cv2.connectedComponentsWithStats(grid)
    minor = stats[:,4]<limit
    minor[0] = False
    if name=="marsh":
        for r in read(site/"rivers.json").values():
            minor[labels[tuple((np.array(r["p"])*8).astype(int).T[::-1])]] = False
        for _,p,_ in original()["paths"].values():
            minor[labels[tuple((np.array(p)*8).astype(int).T[::-1])]] = False
    print(name,minor.sum(),"out of",count-1,"components")
    region = minor[labels].astype("u1")
    del labels
    buf = np.memmap(root/(name+".raw"),"u1","w+",shape=shape)
    radius = 6 if name=="marsh" else 104
    for i in range(0,shape[0],600):
        start = max(0,i-radius-5)
        a = region[start:i+605+radius]
        d = cv2.distanceTransform(1-a,cv2.DIST_L2,5)
        buf[i:i+600] = np.rint(255*np.maximum(0,1-d[i-start:i-start+600]/radius))
    buf.flush()
