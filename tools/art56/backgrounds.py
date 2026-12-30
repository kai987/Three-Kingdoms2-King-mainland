"""Measure the visible background strip above every head. Only read the final WebPs."""
from pick import b,d,get,save
import cv2
import numpy as np

state=get(b/'selection.json')
values={}
for i,k in state['selected'].items():
    img=cv2.imread(str(b/'chips'/(k+'.webp')))
    strip=img[:10,8:-8,::-1].reshape(-1,3).astype(float)
    c=np.median(strip,axis=0)
    dev=np.percentile(abs(strip-c).mean(axis=1),95)
    values[i]=[k,*map(int,c),round(float(dev),2)]
    if i.startswith('clerk-'):
        if max(c)>70 or c[1]<c[0]:print('dark',i,values[i])
    elif c[1]<175 or c[0]<c[2]:print('light',i,values[i])
print('highest deviations',sorted(values.values(),key=lambda v:-v[-1])[:8])
save(b/'backgrounds.json',values)
