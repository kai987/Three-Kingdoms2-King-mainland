"""Conflate the surveyed crossing and its dry approaches, not just the quay symbols."""
import json, math, sys
from pathlib import Path
from copy import deepcopy

path = Path('game/map-gis-data.js')
head, raw = path.read_text().split('GameGISData=')
data = json.loads(raw.rstrip(';\n'))
roads = data['roads']
before = deepcopy(roads)
if 'map-544' in head:
    sys.exit('Already applied to this survey. Run again only after a new survey.')

def parts(i):
    return roads[i][2]

# Western Runan in Wei. Share the shortest north-south ferry before the
# two roads turn in opposite directions. The split is on dry land.
main, spur = parts(280), parts(281)
assert roads[281][:2] == ['runan','yiyang_runan']
spur[:2] = deepcopy(main[:2])
spur[2][1] = main[2][1][:3]+[[1111.21,535.95],[1111.29,536.38],[1111.44,536.78],[1111.69,537.13]]+spur[2][1][-2:]

# Earlier eastern site. Reuse the Jiujiang approach up to the fork.
a,b=parts(337),parts(227)
a[0][1]=b[-1][1][::-1]
a[1][1]=b[-2][1][::-1]
a[2][1]=[a[1][1][-1],[1128.25,531.42],[1128.29,532.08],[1128.12,532.77],
         [1127.71,533.34],[1126.89,533.92]]+a[2][1][6:]

# The named Yanjin landing was drawn on top of an older anonymous crossing.
# Keep the named one, sharing the eastern approach with the Dongjun road.
span,left,right=data['ferries']
assert [row[0] for row in data['ferries']]==['yanjin','baima','cangting']
r=parts(27)
east=parts(39)[0][1]
joins=span[2]
joins[0][-1]=east[38]
joins[1]=[joins[1][0],[1090.1875,439.1875],[1089.65,439.27],[1089.27,439.67],
          [1088.94,440.47],[1088.63,441.61],[1088.13,442.34],[1087.80,443.16],
          [1087.69,444.17],[1087.61,446.21],[1087.45,446.62],[1087.22,446.88]]
r[2][1]=east[:38:-1]+joins[0][::-1]
r[3][1]=span[1]
r[4][1]=joins[1]+r[4][1][6:]
for ferry,i in [(left,43),(right,46)]:
    p=parts(i)
    assert math.dist(p[1][1][0],ferry[1][0])<.5
    p[1][1]=ferry[1]
    p[0][1][-1],p[2][1][0]=ferry[1]
    ferry[2]=[p[0][1][-4:][::-1],p[2][1][:4]]

# Near-identical surveys of the same banks. Move the adjacent dry endpoints
# too. Never cross another channel, reverse the journey, or join two banks.
for i,j,host,section in [(178,1,109,3),(319,1,109,3),(157,5,76,1),(340,1,324,3),
                          (480,3,324,3),(263,1,163,3)]:
    r=parts(i)
    s=parts(host)[section][1]
    if math.dist(s[0],r[j][1][0])>math.dist(s[-1],r[j][1][0]):s=s[::-1]
    assert max(math.dist(s[k],r[j][1][k]) for k in (0,-1))<.5
    r[j][1]=s
    r[j-1][1][-1],r[j+1][1][0]=s[0],s[-1]
changed=[]
for i,(a,b,p,pier) in enumerate(roads):
    q=before[i][2]
    if q==p:continue
    assert q[0][1][0]==p[0][1][0] and q[-1][1][-1]==p[-1][1][-1], i
    for j, (w,points) in enumerate(p):
        if j:assert p[j-1][1][-1]==points[0],(i,j)
        if q[j][1]!=points:
            print(i,a,b,j,w,len(points),round(math.dist(*[points[t]for t in (0,-1)]),2))
    changed.append(i)
print('changed',changed)
if '--write' in sys.argv:
    path.write_text(head.split('globalThis.')[0].rstrip()+' and tools/map-544/ferries.py\nglobalThis.GameGISData='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';\n')
