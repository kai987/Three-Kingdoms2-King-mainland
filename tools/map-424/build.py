from roads import *
protect(enlarge())
ports()
roads()
d['changedSheets']=[]
for k,(x,y,w,z) in [('overview',[312,0,1248,1200]),*grid()]:
    i,j=ij([x,y])
    box=np.s_[i:i+z*8,j:j+w*8]
    if np.any(wet[box]!=oldwet[box]):d['changedSheets'].append(k)
save(OUT/'national.json',d)
save(OUT/'water208.json',h)
from deliver import deliver
deliver()
