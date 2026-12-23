"""Compile the dated D2-2 chart. World-space vectors and shoreline share one grid."""
import base64
import gzip
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy import ndimage as ndi
from scipy.interpolate import CubicSpline
from skimage.graph import route_through_array

sys.path.insert(0, 'tools/map-411')
from research import items

out = Path('build/m412')
net = json.load(open('build/m410/public/network.json'))
original = json.loads(Path('game/map-harbour-data.js').read_text().split('=',1)[1].strip().rstrip(';'))
old = original['lanes']
prior = np.fromfile('build/m410/banks.raw','u1').reshape(1200,1248)
wet = np.zeros_like(prior)
sea = np.zeros_like(prior)
Y,X = np.indices(wet.shape)
ox = np.array([1092,300])
grid = lambda p: np.floor((np.asarray(p)-ox)*8).astype(int)
world = lambda p: (np.asarray(p)+.5)/8+ox
points = lambda a: np.round(a,3).tolist()
def inside(p):
    x,y = grid(p)
    return 0<=x<1248 and 0<=y<1200

def eq(p):
    return points((np.asarray(p)-[72,50])*[26,-30])

ref = {i['id']:eq(i['coords']) for i in items if i['coords']}
moves = {i['original']:ref[i['id']] for i in items if i['group']=='port' and i['coords']}
lanes = {}
def curve(nodes):
    a = np.asarray(nodes)
    t = np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]
    keep = np.r_[True,np.diff(t)>.01]
    # Short tangent-preserving arcs through each surveyed control.
    f = CubicSpline(t[keep],a[keep],bc_type='natural')
    stations = np.unique(np.r_[t,np.arange(.38,t[-1],.38)])
    xy = f(stations)
    # A restrained meander on long lowland reaches, with zero displacement
    # and zero derivative at every tie point. Shared legs are computed once.
    j = np.clip(np.searchsorted(t[keep],stations)-1,0,sum(keep)-2)
    length = np.diff(t[keep])[j]
    phase = (stations-t[keep][j])/length
    tangent = f(stations,1)
    normal = tangent[:,::-1]*[1,-1]
    swing = np.sin(np.pi*phase)**2 * np.minimum(.48,length*.035)
    return points(xy+normal*(swing*np.sin(.59*stations))[:,None])

def bed(line,w,end=None):
    ps = grid(line)
    for (x,y),r in zip(ps,np.linspace(w,end or w,len(ps))):
        cv2.circle(wet,(x,y),round(r+.48*np.sin(x*.19+y*.26)),1,-1)
    cv2.polylines(wet,[ps.astype('int32')],False,1,round(min(w,end or w)*1.65))

# Align the outer ends of the historical corridor to the unchanged neighbour
# and keep the two working sea piers at the heads of small tidal bays.
coast = ref['north'][:-1]+ref['west'][:-1]+ref['mouth'][:-1]+ref['south']
coast[2:3] = [[1236,304.8],[1234,306.1]]
coast[-6:-3] = [[1222,383.7],[1224.5,384.1],[1228,384.6],[1233,385.3]]
coast[-1] = [1248,377.55]
shore = curve(coast)
cv2.fillPoly(sea,[grid(shore+[[1249,299]]).astype('int32')],1)
# Retain the offshore Haiqu boundary and its anchorage.
sea[(Y>900)&(X>1050)] = prior[(Y>900)&(X>1050)]
wet |= sea
# Lower Yellow River. Preserve the precise hand-offs on both sides of the tile.
a,b,c,d,e,f = ('710,316:811,278','811,278:825,273','825,273:873,245',
               '873,245:932,218','932,218:964,199','964,199:995,187')
h = ref['yellow']
cut = next(i for i,p in enumerate(old[a]) if p[1]<448)
lanes[a] = old[a][:cut-1]+curve([old[a][cut-1]]+h[1:4])
lanes[b] = curve(h[3:9]+[old[b][-1]])
lanes[c] = curve([old[c][0]]+[[1128,423.5]]+h[12:19])
lanes[d] = curve(h[18:22]+[old[d][-1]])
lanes[e] = curve([old[e][0]]+h[22:24]+[old[e][-1]])
lanes[f] = curve([old[f][0]]+h[25:-1]+[old[f][-1]])
for key,r in zip((a,b,c,d,e,f),(12,13,14,15,16,17)):
    bed(lanes[key],r,r+1)
bed(curve([old[f][-1],[1206,373.9]]),18,20)
ji = ref['ji'].copy()
ji[4] = [1174.1,395.5]
bed(curve([[1158.8,410.2],[1160.6,407.9],[1161,406.9],ji[0]]),1,4)
bed(curve(ji+[[1209,380],[1214,378]]),4,9)
for name,key,idx in [('si','945,286:966,340',2),('yi','1001,287:1006,354',8)]:
    p = ref[name]
    bed(curve(p[:idx+1]),3,6)
    tail = next(i for i,q in enumerate(old[key]) if q[1]>448)
    lanes[key] = curve((p[idx:-2] if name=='si' else [p[idx],[1206.9,447.65],[1203,448.2],[1200.4,447.96]])+[old[key][tail]])+old[key][tail+1:]
    bed(lanes[key],6,7)
# Keep the minor east-bank stream that continues beyond the southern boundary.
bed(curve([[1201.9,416.4],[1202,421],[1205.2,427],[1205,435],[1208.4,441],[1208.2,446],[1206.5,450]]),3,6)

# Bai ditch and Zhang. The original transfer stays the same graph node.
bai,upper,lower = '812,277:836,249','836,249:863,224','863,224:941,165'
z = ref['zhang']
lanes[bai] = curve(ref['bai'])
lanes[upper] = curve([ref['bai'][-1]]+z[:2]+[old[upper][-1]])
lanes[lower] = curve([old[upper][-1]]+z[4:9]+[old[lower][-1]])
for key,r in [(bai,6),(upper,7),(lower,9)]:
    bed(lanes[key],r,r+1)
bed(curve([old[lower][-1]]+z[10:]),9,11)
fu = '831,198:879,168'
lanes[fu] = curve([old[fu][0]]+ref['fu'][1:-1]+[old[fu][-1]])
bed(lanes[fu],6,8)

# Combine common channels. The Pinglu reach, the transfer to Zhangwu
# and the approach from Hejian use exactly the same bends on shared runs.
p,q,s,t,u,v = ('855,166:898,136','898,136:933,141','879,168:956,135',
               '956,135:933,141','941,165:956,135','116.88,38.31:116.77,38.68')
join = ref['pinglu'][0]
fork = ref['pinglu'][2]
lanes[p] = curve([old[p][0],[1136,359],[1144.5,356],[1149,351],old[p][-1]])
reach = curve([fork,ref['pinglu'][3],old[t][-1]])
lanes[q] = curve([old[q][0],[1155,343.8],fork])+reach[1:]
lanes[t] = curve([old[t][0],[1169,330.6],[1166,335.1],old[t][-1]])
lanes[v] = curve([old[v][0],[1163,347.5],fork])+reach[1:]
lanes[u] = lanes[v]+lanes[t][-2::-1]
lanes[s] = curve([old[s][0],[1149,361.8],join,ref['pinglu'][1],fork])+reach[1:]+lanes[t][-2::-1]
for key in (p,q,s,t,v):
    bed(lanes[key],6,7)
xin = '117.2,39.87:118.72,39.7'
lanes[xin] = curve(ref['xin'])
bed(lanes[xin],6)
bed(curve(ref['quan'][:-1]+[[1181.4,310.1],ref['quan'][-1]]),7)
bed(curve([[1213.6,300]]+ref['ru'][1:]),6,10)
for key in ('956,135:936,84','936,84:943,109','943,109:978,73','956,135:993,155'):
    bed(old[key],9)
# Tributaries with fixed neighbouring ends. Avoid severing western headwaters.
for nodes,r in [
    ([[1092,305],[1099,302.8],[1103,300]],6),
    ([[1146.5,300],[1148.8,310],[1152,321],[1157,326],[1172.938,326.562]],9),
    ([[1158.8,300],[1158.5,303.6],[1156,305]],6),
    ([[1092,351],[1103,354],[1111,353.8],[1123,361],[1132.438,361.812]],6),
    ([[1114,310],[1124,314],[1130,325],[1143,333],[1153.062,339.812]],5),
    ([[1092,392.5],[1096,399],[1103,405],[1108,416],[1102.4,431.1]],6),
    ([[1108,416],[1109,402],[1111,380],[1117.312,369.938]],5),
    ([[1117.312,369.938],[1123,370],[1132.438,361.812]],5),
    ([[1121,362],[1115,359],[1113,354]],4),
]:
    bed(curve(nodes),r)
edge = np.minimum.reduce([X,Y,1247-X,1199-Y])
wet[edge<3] = prior[edge<3]
# Never strand sea routes on the newly reconstructed intertidal flats.
# Relocate interior links only, retaining crossings outside this sheet.
def samples(line,step=.035):
    a = np.array(line)
    lengths = np.linalg.norm(np.diff(a,axis=0),axis=1)
    ok = np.ones(len(lengths),dtype=bool)
    for i in range(2):
        ok &= np.maximum(a[1:,i],a[:-1,i])>=ox[i]
        ok &= np.minimum(a[1:,i],a[:-1,i])<=ox[i]+[156,150][i]
    if not ok.any():
        return np.empty((0,2),int)
    ps = np.vstack([np.linspace(a[i],a[i+1],int(lengths[i]/step)+2) for i in np.where(ok)[0]])
    x,y = grid(ps).T
    return np.array([y,x]).T[(x>=0)&(x<1248)&(y>=0)&(y<1200)]

future = ('114.53,','115.72,','115.55,')
def inspect():
    for k,r in old.items():
        xy = samples(lanes.get(k,r))
        if not len(xy) or k.startswith(future):
            continue
        hit = xy[wet[tuple(xy.T)]==0]
        if len(hit):
            print(k,len(hit),world(hit[0,::-1]),world(hit[-1,::-1]))
    for t in net['towns']:
        for pt in ([t['x'],t['y']],[t['a'],t['b']]):
            if inside(pt) and wet[tuple(grid(pt)[::-1])]:
                print('town',t['name'],pt)
    for pi in net['ports']:
        pt = moves.get(pi['id'],pi['p'])
        if not wet[tuple(grid(pt)[::-1])]:
            print('dry',pi['name'])
    cv2.imwrite(str(out/'wet.png'),cv2.resize(wet*255,(624,600)))

# Low-gradient corridors. Cutting across the water costs more than skirting
# a bank. Stop the dry search at the pier to avoid a spurious midstream turn.
binary = gzip.decompress(Path('build/m410/public/layers.bin').read_bytes())
slope = np.frombuffer(binary,'<u2',2160*1800,4*2160*1800).reshape(1800,2160)
grade = cv2.resize(slope.astype('f4'),(1248,1200),interpolation=cv2.INTER_AREA)/10
depth = ndi.distance_transform_edt(wet)
shore_dist = ndi.distance_transform_edt(1-wet)
cost = 1 + np.minimum(3,ndi.gaussian_filter(grade,4)*.12) + 1.5*np.exp(-shore_dist/4) + 12*wet
roads = {}
def port_road(row,to):
    i = next(i for i,q in enumerate(row) if inside(q))
    start = row[i]
    a,b = grid([start,to])[:,::-1]
    lo = np.maximum(np.minimum(a,b)-60,0)
    hi = np.minimum(np.maximum(a,b)+61,wet.shape)
    sl = np.s_[lo[0]:hi[0],lo[1]:hi[1]]
    local = cost[sl].copy()
    quay = np.hypot(X[sl]-b[1],Y[sl]-b[0]) < depth[tuple(b)]+2
    local[quay] = 1
    r,_ = route_through_array(local,a-lo,b-lo)
    r = world((np.array(r)+lo)[:,::-1])
    simp = cv2.approxPolyDP(r.astype('f4'),.42,False).reshape(-1,2)
    simp[0],simp[-1] = start,to
    path = np.array(curve(simp))
    # Two corner cuts keep endpoints and reduce switchbacks on mixed slopes.
    for _ in range(2):
        path[1:-1] = path[:-2]*.25+path[1:-1]*.5+path[2:]*.25
    return row[:i]+points(path)

def build():
    inspect()
    for pi in net['ports']:
        key = pi['id']
        to = moves.get(key,pi['p'])
        roads[key] = {k:port_road(r,to) for k,r in original['roads'][key].items()}
        for path in roads[key].values():
            ij = samples(path)
            w = wet[tuple(ij.T)]
            print(key,to,round(depth[tuple(grid(to)[::-1])]/8,2),'crossings',np.count_nonzero(np.diff(w)==255))
    # Additional approaches for inactive commanderies and optional sea routes.
    for key in ('hejian@855,166','zhangwu@933,141','bohai@992,184'):
        roads[key] = {k:port_road(r,r[-1]) for k,r in original['roads'][key].items()}
    # The ferry graph is visual only. Bank pins follow the local normal of
    # the surveyed stream. Keep the paired landings out of the water mask.
    ferries = {}
    for name,key in [('yanjin',a),('baima',b),('cangting',c)]:
        pt = np.array(ref[name])
        arc = np.array(lanes[key])
        i = np.argmin(np.linalg.norm(arc-pt,axis=1))
        vec = arc[i+2]-arc[i-2]
        normal = np.array([-vec[1],vec[0]])/np.linalg.norm(vec)
        pair = []
        for sign in (1,-1):
            for step in range(1,150):
                q = pt+normal*sign*step*.05
                if inside(q) and shore_dist[tuple(grid(q)[::-1])]>=2:
                    pair.append(q)
                    break
        assert len(pair)==2
        ferries[name] = points(pair)
    # Distance fields for the terrain shader and local dry texture samples.
    fields = [depth-shore_dist, ndi.distance_transform_edt(1-sea),
              ndi.distance_transform_edt(sea), ndi.distance_transform_edt(1-prior),
              ndi.distance_transform_edt(prior)]
    np.stack(fields).astype('<f4').tofile(out/'fields.raw')
    wet.tofile(out/'wet.raw')
    sea.tofile(out/'sea.raw')
    # One bit per cell, decoded once by the browser.
    data = dict(roads=roads,lanes=lanes,ferries=ferries,
                mask=base64.b64encode(np.packbits(wet)).decode())
    Path('game/map-d22-412-data.js').write_text('// Generated by tools/map-412/chart.py\nglobalThis.GameD22Data='+
        json.dumps(data,separators=(',',':'))+';\n')
    print('crossings',ferries)

if __name__=='__main__':
    build()
