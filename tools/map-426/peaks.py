"""Local summits from DEM, never based on the texture atlas."""
from atlas import *
import json
z,slope,relief,form,shade,wet=layers()
# One local maximum per ridge neighbourhood. Filter flat plateaus, valley
# floors and shore cells before projecting a silhouette down the slope.
height=cv2.resize(z,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA).astype('f')
rise=relief[2::4,2::4]
steep=slope[2::4,2::4]
rank=height+.67*rise+.54*steep
rank[(rise<132)|(height<200)|(wet[2::4,2::4]!=0)]=-1
peak=cv2.dilate(rank,np.ones((23,31),'u1'))
rows=[]
for y,x in np.argwhere((rank==peak)&(peak>410)):
    j,i=y*4+2,x*4+2
    level=int(height[y,x])
    relief_m=int(rise[y,x])
    if level<500 and relief_m<225:continue
    dry=(j<2800 and i<10350) or (i<5100 and j<6060)
    if dry and (relief_m<245 or level<1070):continue
    kind=0 if level>3950 else 2 if dry else 1 if 7900<i<9160 and j<3640 else (8 if j>4750 else 5) if relief_m>450 else 6 if j>4600 else 3 if level>2000 else 4
    rows.append([int(i),int(j),kind,level,relief_m])
save(work/'peaks.json',rows)
print('DEM peaks',len(rows))
