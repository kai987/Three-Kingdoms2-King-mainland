"""Compare all successful trials per person and flag within-pool face similarities."""
from pathlib import Path
from collections import Counter,defaultdict
import json,numpy as np
from itertools import combinations
b=Path('build/art56')
d=Path('docs/verification/art56')
def get(f):return json.loads(f.read_text()) if f.exists() else {}
def save(f,obj):f.write_text(json.dumps(obj,indent=1,ensure_ascii=False)+'\n')
def rank(t):
    delta=t['drift']
    cost=sum(v/(2 if k in ['x','y'] else 5.48) for k,v in delta.items())
    return cost+10*(1-t['match'])+sum(v>(2 if k in ('x','y') else 5.48) for k,v in delta.items())
def pick():
    base=get(d/'base.json')
    pages={**get(d/'first.json'),**get(d/'extra.json')}
    reject=get(d/'review.json')
    trials={}
    pending=set()
    scored=[]
    for key,ids in pages.items():
        f=b/'scores'/f'{key}.json'
        if not f.exists():
            pending.update(ids)
            continue
        scored.append(key)
        data=get(f)
        for i,who in enumerate(ids,1):
            k=f'{key}-{i:02}'
            t=data.get(k,dict(id=who,reason='layout'))
            assert t['id']==who
            if k in reject:t['reason']=reject[k]
            trials[k]=t
    for file in sorted((b/'framed').glob('*.json')):
        for k,t in get(file).items():
            ref=trials[k.removesuffix('-frame')]
            assert ref['id']==t['id'] and ref.get('reason','') in ('','chin')
            if k in reject:t['reason']=reject[k]
            trials[k]=t
    for k in get(d/'headwear.json'):
        if k+'-frame' in trials and 'reason' not in trials[k+'-frame']:
            trials[k]['reason']='light-headwear'
    ok={}
    for k,t in trials.items():
        if 'reason' in t:continue
        who=t['id']
        if who not in ok or rank(t)<rank(trials[ok[who]]):ok[who]=k
    selected={i:ok[i] for i in base if i in ok}
    assert len(set(trials[k]['sha'] for k in ok.values()))==len(ok)
    missing=[i for i in base if i not in ok and i not in pending]
    print(len(scored),'of',len(pages),'pages,',len(trials),'attempts',len(ok),'selected,',len(missing),'retakes ready')
    print(Counter(t.get('reason','ok') for t in trials.values()).most_common(12))
    print(Counter(base[i]['z'] for i in missing))
    summary=dict(selected=selected,missing=missing,pending=sorted(pending),trials=trials)
    save(b/'selection.json',summary)
    return base,summary
def compare(base,result):
    buckets=defaultdict(list)
    new={}
    for i,k in result['selected'].items():
        buckets[base[i]['pool']].append(i)
        new[i]=np.load(b/'vectors'/(result['trials'][k]['sha']+'.npy'))
    review=[]
    for group in buckets.values():
        for i,j in combinations(group,2):
            score=float(new[i]@new[j])
            if score>=.8:review.append([round(score,6),i,j])
    save(b/'pairs.json',sorted(review,reverse=True))
    print('screen',len(review),'review',sum(s[0]>=.85 for s in review))
if __name__=='__main__':
    import sys
    base,result=pick()
    if '--pairs' in sys.argv:compare(base,result)
