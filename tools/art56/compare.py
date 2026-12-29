"""Choose between redraws of the same person and check the resulting full pools."""
from pick import b,d,save,get,compare,pick,rank
from collections import Counter,defaultdict
from itertools import combinations
import numpy as np

def main():
    base,result=pick()
    trials=result['trials']
    best=result['selected']
    pools=defaultdict(list)
    original={}
    current={}
    for i,k in best.items():
        pools[base[i]['pool']].append(i)
        original[i]=np.load(b/'vectors'/(base[i]['h']+'.npy'))
        current[i]=np.load(b/'vectors'/(trials[k]['sha']+'.npy'))
    # Give priority to preserving the original face, then distinguish it from its closest peers.
    studies=list(dict.fromkeys(get(d/'studies.json')+get(d/'additional.json')))
    full_check=list(dict.fromkeys(get(d/'extra.json')['yf001']))
    for i in studies+full_check:
        if i not in best:continue
        peers=current if i in full_check else pools[base[i]['pool']]
        others=np.array([current[j] for j in peers if j!=i])
        weight,cutoff=(300,.813) if i in full_check else (200,.78)
        candidates=[]
        for cell,t in trials.items():
            if t['id']!=i or 'reason' in t:continue
            vec=np.load(b/'vectors'/(t['sha']+'.npy'))
            peak=float(np.max(others@vec))
            candidates.append((rank(t)+weight*max(0,peak-cutoff),cell))
        best[i]=min(candidates)[1]
        current[i]=np.load(b/'vectors'/(trials[best[i]]['sha']+'.npy'))
    compare(base,result)
    save(b/'selection.json',result)
    pairs=[]
    for pool,ids in pools.items():
        for a,c in combinations(ids,2):
            pairs.append([a,c,float(original[a]@original[c]),float(current[a]@current[c])])
    used=[trials[k] for k in best.values()]
    print('checks',len(pairs),'max',max(v[3] for v in pairs),'old',max(v[2] for v in pairs))
    save(b/'screen.json',sorted([[round(q,6),round(u,6),a,c] for a,c,u,q in pairs if max(q,u)>=.8],reverse=True))
    if len(used)<1568:return
    stats={'count':len(used),'cells':sum(len(x) for x in get(d/'first.json').values())+sum(len(x) for x in get(d/'extra.json').values()),
           'pages':len(get(d/'first.json'))+len(get(d/'extra.json')),'framingTrials':sum(k.endswith('-frame') for k in trials),
           'selectedFrames':sum(k.endswith('-frame') for k in best.values()),'oldFrontalUp':sum(t['z']=='F' and t['y']>0 for t in base.values()),
           'comparisons':len(pairs),'oldPeak':max(t[2] for t in pairs),'newPeak':max(t[3] for t in pairs),
           'oldScreen':sum(t[2]>=.80 for t in pairs),'newScreen':sum(t[3]>=.80 for t in pairs),
           'requiredReview':sum(t[3]>=.85 for t in pairs),'meaning':'SFace cosine similarity for triage only'}
    targets=dict(x=2,y=2,gap=5.48,eyes=5.48,chin=5.48)
    for f in ['x','y','gap','eyes','chin','match']:
        a=[t[f] for t in used]
        stats[f]=dict(min=min(a),median=float(np.median(a)),max=max(a))
        if f!='match':
            values=[t['drift'][f] for t in used]
            stats[f]['drift']=dict(target=targets[f],within=sum(v<=targets[f] for v in values),
                        median=float(np.median(values)),max=max(values))
    for prefix in ('clerk-','local-','kin-'):
        stats[prefix]=[Counter(t['z'] for t in used if t['id'].startswith(prefix) and base[t['id']]['sex']==sex) for sex in [0,1]]
    save(d/'results.json',stats)
    save(d/'screen.json',get(b/'screen.json'))
    print(stats)
if __name__=='__main__':main()
