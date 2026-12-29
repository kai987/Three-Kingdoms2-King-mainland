"""Collect only qualifying takes. Leave the historical source and unmatched IDs visible."""
from pathlib import Path
from collections import Counter,defaultdict
from plan import read,save,sha,b,d
import sys, shutil, subprocess
base=read(d/'base.json')
pages=read(d/'first.json')
if (d/'retakes.json').exists():pages.update(read(d/'retakes.json'))
review=read(d/'review.json') if (d/'review.json').exists() else {}
def collect():
    pool=defaultdict(list)
    allrows={}
    done=set()
    for fn in sorted((b/'scores').glob('*.json')):
        page=pages[fn.stem]
        for name,t in read(fn).items():
            t=t.copy()
            uid=t['id']
            assert uid==page['ids'][int(name[-2:])-1]
            if name in review:
                t['reason']='review'
            done.add(uid)
            allrows[name]=t
            if 'reason' not in t:pool[uid].append(name)
    best={}
    for uid,keys in pool.items():
        def score(k):
            x=allrows[k]
            margin=x['gap']/x['side']
            return (.05<=margin<=.10, x['match']-2*abs(margin-.067)-.12*abs(x['eye']-.47))
        k=max(keys,key=score)
        best[uid]=dict(allrows[k],source=k)
    missing=sorted(done-set(best))
    return allrows,best,missing
def report():
    full,best,retry=collect()
    save(b/'best.json',best)
    save(b/'retry.json',retry)
    print('sheets',len(list((b/'scores').glob('*.json'))),'scored',len(full),'distinct',len(best)+len(retry),'accepted',len(best),'pending',1282-len(best),'retake',len(retry))
    print(Counter(t.get('reason','ok') for t in full.values()))
    print('first by group',Counter(base[str(i)]['group'] for i in best))
    print('gap%',Counter(round(100*t['gap']/t['side']) for t in best.values()))
    print('likeness',Counter(round(t['match'],1) for t in best.values()))
    return full,best,retry
def install(full,best,retry):
    assert not retry and len(best)==1282 and len(set(t['sha'] for t in best.values()))==1282
    assert set(map(int,best))=={int(i) for i,r in base.items() if r['advice']!='暂留'}
    output={}
    for i,t in sorted(best.items()):
        r=base[str(i)]
        dest=Path('game')/r['path']
        assert sha(dest) in (r['sha'],t['sha'])
        file=b/'chips'/(t['source']+'.webp')
        assert sha(file)==t['sha'] and t['sha']!=r['sha']
        assert t['side']>=274 and abs(t['yaw'])<=25 and -10<t['pitch']<=16 and (abs(t['yaw'])>=10 or t['pitch']<=0)
        output['/'+r['path']]=dict(t,old=r['sha'],key=r['key'],group=r['group'])
    for path,t in output.items():shutil.copyfile(b/'chips'/(t['source']+'.webp'),'game'+path)
    save(d/'installed.json',output)
    save(d/'all.json',full)
    # Preserve exact UTF-8 prompt text including whitespace.
    prompts=read(d/'prompts.json') if (d/'prompts.json').exists() else {}
    for k in pages:
        prompt=d/'prompts'/(k+'.txt')
        if prompt.exists():prompts[k]=prompt.read_text()
    save(d/'prompts.json',prompts)
    import hashlib
    save(d/'sheets.json',{k:dict(sha=sha(b/'raw'/(k+'.png')),guide=sha(b/'ref'/(k+'.png')),prompt=hashlib.sha256(prompts[k].encode()).hexdigest()) for k in pages})
if __name__=='__main__':
    summary=report()
    if '--install' in sys.argv:install(*summary)
