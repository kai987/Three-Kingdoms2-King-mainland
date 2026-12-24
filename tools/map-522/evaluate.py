"""Re-evaluate roster using the *corrected* five-point measurement, on decoded WebPs."""
from pathlib import Path
import sys,json,hashlib,collections
import numpy as np
from prepare import b,d,records
sys.path.insert(0,str(b))
from landmarks import aligned,feature,eye_detail,cv2
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(path,o):path.write_text(json.dumps(o,ensure_ascii=False,indent=1)+'\n')
roster=read(d.parent/'map-521/review.json')['people']
base=records(d/'baseline.jsonl')
before=records(b/'before.jsonl')
old=records(d.parent/'map-520/selection.jsonl')
matrix=np.load(d.parent/'map-521/v520.npy',allow_pickle=False)
orig=matrix@matrix.T
ids=np.array([r['id'] for r in base])
women=np.array([r['women'] for r in roster])
mask=np.triu(ids[:,None]!=ids[None,:],1)
female=mask&women[None,:]&women[:,None]
def pairs(m,scope):
    return {(int(i),int(j)):float(m[i,j]) for i,j in np.argwhere(scope&(m>=.85))}
prior=pairs(orig,mask)
assert len(prior)==143 and mask.sum()==748472
def screen(final=False):
    plans=read(d/'sheets.json')
    selected=read(d/'choices.json') if (d/'choices.json').exists() else {}
    selected={int(i):v for i,v in selected.items()}
    work={r['n'] for r in roster if r['action'] in ['精修','重绘','对照候选']}
    fixed={r['n'] for r in roster if r['action'] in ['精修','重绘']}
    retain=set(map(int,read(d/'retain.json')))
    assert retain<=work-fixed and len(work)==201 and len(fixed)==123
    poses=before.copy()
    vectors=matrix.copy()
    renders=['old']*len(poses)
    history=[]
    for key,plan in plans.items():
        meta=b/'meta'/f'{key}.json'
        if not meta.exists():
            assert not final,key
            continue
        sheet=read(meta)
        assert sha(b/'raw'/f'{key}.png')==sheet['sha']
        assert plan['n']==1 or min(sheet['x']['strength']+sheet['y']['strength'])>=10,key
        cues=read(b/f'{key}.expressions.json')
        m=records(b/'measured'/f'{key}.jsonl')
        assert len(m)==len(plan['ids'])==plan['n']**2
        for i,t,r in zip(plan['ids'],sheet['tiles'],m,strict=True):
            assert i==r['num']==t['num'] and t['id']==base[i]['id'] and i in work
            assert t['hash']==r['sha']==sha(Path(t['path']))
            approved=selected.get(i)==key and (renders[i]=='old' or i in selected) and i not in retain
            cue=cues[str(i)]
            history.append(dict(num=i,key=key,sha=r['sha'],cue=cue,used=approved))
            if approved:
                assert renders[i]=='old'
                poses[i]=r
                renders[i]=key
                if not any(r['pose']): print('no face',key,i);continue
                vectors[i]=feature(t['path'],r)
                if not cue or cue[0]>.12 or cue[1]>.62:print('expression',i,base[i]['name'],cue)
    changed={i for i,v in enumerate(renders) if v!='old'}
    print('Included',len(changed),'outstanding',sorted(work-retain-changed))
    if final:
        assert set(selected)==changed==work-retain and not {20,31}&changed
        assert len(history)==sum(len(q['ids']) for q in plans.values())
    choices=[]
    bad=[]
    for i,r in enumerate(poses):
        if not any(r['pose']):bad.append(i);continue
        x,y=map(float,aligned(r['pose'])[:2])
        flip=base[i]['flip']
        # Preserve a character's original left or right presentation in the UI.
        oldx=old[i]['x']
        if i in changed and abs(x)>8 and abs(oldx)>8:flip=x*oldx<0
        if flip:x=-x
        zone=4+int(x>=10)-int(x<=-10)+3*(int(y<=-10)-int(y>=10))
        if zone>=6:bad.append(i)
        choices.append(dict(num=i,x=round(x,6),y=round(y,6),flip=bool(flip),zone=zone,key=renders[i]))
    print('downward or failed',bad)
    assert not final or not bad
    scores=vectors@vectors.T
    after=pairs(scores,mask)
    print('matches',len(after),'women',len(pairs(scores,female)),'max',scores[mask].max(),'female max',scores[female].max())
    conflicts=[]
    for (i,j),v in after.items():
        if not {i,j}&changed:continue
        conflicts.append((i,j))
        print('*' if (i,j) not in prior else '=',i,base[i]['name'],j,base[j]['name'],round(v,4),renders[i],renders[j])
    dump(b/'conflicts.json',conflicts)
    dump(b/'chosen.json',choices)
    if not final:return
    assert len(after)<len(prior) and not pairs(scores,female)
    assert len({r['sha'] for r in poses})==1224
    assert all(old[i]['sha']!=poses[i]['sha'] for i in changed)
    (b/'after.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in poses))
    np.save(d/'after.npy',vectors)
    dump(d/'review.json',history)
    dump(d/'pairs.json',[[i,j,round(float(orig[i,j]),7),round(float(scores[i,j]),7)] for i,j in sorted(set(prior)|set(after))])
    print('changed sources',collections.Counter(roster[i]['action'] for i in changed))
if __name__=='__main__':screen('--final' in sys.argv)
