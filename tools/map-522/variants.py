"""Select the most distinctive available new painting of each officer after manual exclusions."""
from evaluate import *
keys=read(d/'sheets.json')
skip=read(d/'reject.json') if (d/'reject.json').exists() else {}
# Pass two uses a locked pass-one reference. Prefer its higher resolution
# only if the number of above-threshold pairs does not increase.
detail={k for k,v in keys.items() if isinstance(v['source'][0],str)}
first='--first' in sys.argv
locked={} if first else {int(i):k for i,k in read(d/'first/choices.json').items()}
frozen=None if first else np.load(d/'first/after.npy',allow_pickle=False)
pool=collections.defaultdict(list)
for key,group in keys.items():
    if first and key in detail:continue
    path=b/'measured'/f'{key}.jsonl'
    if not path.exists(): continue
    cues=read(b/f'{key}.expressions.json')
    for row in records(path):
        i=row['num']
        if not first and key not in detail and locked[i]!=key:continue
        cue=cues[str(i)]
        if not any(row['pose']) or not cue or cue[0]>.12 or cue[1]>.62 or aligned(row['pose'])[1]<=-10 or str(i) in skip.get(key,{}):
            print('set aside',key,i,cue)
            continue
        vec=frozen[i] if locked.get(i)==key else feature(b/'tiles'/f'{key}-{i}.webp',row)
        pool[i].append((key,vec))
v=matrix.copy()
chosen={}
for i,opts in pool.items():
    chosen[i],v[i]=opts[0]
for _ in range(12):
    updates=0
    for i,opts in sorted(pool.items()):
        if len(opts)<2: continue
        def rank(option):
            key,q=option
            sim=v[ids!=ids[i]]@q
            return (np.count_nonzero(sim>=.85),key not in detail,float(np.maximum(sim-.83,0).sum()),float(sim.max()))
        name,a=min(opts,key=rank)
        if name!=chosen[i]:
            chosen[i]=name
            v[i]=a
            updates+=1
    if not updates:break
result={str(k):chosen[k] for k in sorted(chosen)}
if first:assert result==read(d/'first/choices.json')
else:dump(d/'choices.json',result)
