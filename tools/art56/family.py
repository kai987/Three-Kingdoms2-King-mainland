"""Compare every pair in the final set, including portraits from different regions."""
from pick import b,d,get,save
import numpy as np
s=get(b/'selection.json')
best=s['selected']
ids=sorted(best,key=lambda i:i.startswith('kin-'))
kin=sum(i.startswith('kin-') for i in ids)
m=np.stack([np.load(b/'vectors'/(s['trials'][best[i]]['sha']+'.npy')) for i in ids])
summary={}
for group,a,c in [('siblings',m[-kin:],m[-kin:]),('clerks',m[-kin:],m[:-kin]),('allClerks',m[:-kin],m[:-kin])]:
    scores=a@c.T
    r,j=np.triu_indices(len(a),1) if group!='clerks' else np.indices(scores.shape).reshape(2,-1)
    v=scores[r,j]
    high=np.where(v>=.85)[0]
    src=ids[:-kin] if group=='allClerks' else ids[-kin:]
    dst=ids[-kin:] if group=='siblings' else ids[:-kin]
    pairs=sorted([[round(float(v[i]),6),src[r[i]],dst[j[i]]] for i in high],reverse=True)
    summary[group]=dict(total=len(v),peak=float(v.max()),review=pairs)
    print(group,len(v),len(high),float(v.max()),pairs[:5])
save(b/'family.json',summary)
if len(best)==1568:save(d/'family.json',summary)
