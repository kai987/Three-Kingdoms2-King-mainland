"""Distinct from all other people, including variants and other new candidates."""
from pathlib import Path
import json,numpy as np,sys
from collections import Counter
b=Path('build/art55')
d=Path('docs/verification/art55')
def load(f):return json.loads(f.read_text())
base=load(d.parent/'art37/base.json')
keys=np.array([base[str(i)]['key'] for i in range(len(base))])
first=load(d/'first.json')
pages=dict(first)
if (d/'retakes.json').exists():pages.update(load(d/'retakes.json'))
manual=load(d/'review.json') if (d/'review.json').exists() else {}
before=np.load(b/'matrix.npy')
mat=before.copy()
target=set(i for page in first.values() for i in page['ids'])
assert len(target)==166
mat[list(target)]=0
chosen={};sheets={};seen=set();fail={}
for name,page in pages.items():
    file=b/'scores'/(name+'.json')
    if not file.exists():continue
    sheet=load(b/'cuts'/file.name)
    cells=load(file)
    sheet['cells']=cells
    sheets[name]=sheet
    if 'error' in sheet:
        seen.update(page['ids'])
        for i in page['ids']:fail[i]='layout'
    for source,t in cells.items():
        i=t['id']
        assert i in target
        seen.add(i)
        notes=manual.get(source,{})
        if 'gap' in notes:
            t['automaticGap']=t['gap']
            t['gap']=notes['gap']
            t['note']=notes['note']
        why=[x for x in t.get('reason','').split('+') if x and x!='edge']
        if t.get('gap',0)<t.get('side',1)*.05 or t.get('gap',0)>t.get('side',1)*.10:why.append('edge')
        if notes.get('reject'):why.append(notes['reject'])
        if i in (147,148,186,354,512,729,735) and not any('/face-' in r for r in load(b/'raw'/file.name)['refs']):
            why.append('cover')
        if 'match' in t and t['match']>=.55:
            v=np.load(b/'vectors'/(t['sha']+'.npy'))
            val=mat@v
            val[keys==keys[i]]=-1
            j=int(val.argmax())
            t['nearest']=[j,round(float(val[j]),6)]
            if val[j]>=.85:why.append('lookalike')
            if not why:
                if i in chosen:why.append('alternate')
                else:
                    chosen[i]=dict(t,source=source)
                    chosen[i].pop('reason',None)
                    mat[i]=v
        if why:
            t['reason']='+'.join(why)
            fail[i]=t['reason']
        else:t.pop('reason',None)
missing=sorted(seen-set(chosen))
print('masters',len(sheets),'measured',len(seen),'ok',len(chosen),'repaint',len(missing),Counter(fail[i] for i in missing))
print(' '.join(str(i)+':'+fail[i] for i in missing))
out=dict(sheets=sheets,selected=chosen,missing=missing)
(b/'selection.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
if '--record' in sys.argv or '--verify' in sys.argv:
    assert len(chosen)==len(target) and set(sheets)==set(pages)
    report=load(d/'scan.json')
    scores=mat@mat.T
    pairs=[[n,i,j,round(float(scores[i,j]),6)] for n,i,j,_,_ in report['pairs']]
    nearest={};same=[];flag=[];count=0
    for i in sorted(target):
        v=scores[i].copy()
        for j in range(len(base)):
            if j in target and j<=i:continue
            if keys[i]==keys[j]:same.append([i,j,round(float(v[j]),6)]);continue
            count+=1
            if v[j]>=.85:flag.append([i,j,round(float(v[j]),6)])
        v[keys==keys[i]]=-1
        nearest[i]=[int(v.argmax()),round(float(v.max()),6)]
    assert not flag,flag
    # Run the exact cross-character population used to generate the art54 queue,
    # independently of the queue's entries and the smaller set of new paintings.
    previous=load(d.parent/'art54/audit.json')
    subjects={r['id'] for r in load(d.parent/'art54/installed.json').values()}
    assert len(subjects)==previous['updated']
    past=[];current=[];population=0
    for i in sorted(subjects):
        old=before@before[i]
        new=mat@mat[i]
        for j,value in enumerate(old):
            if j in subjects and j<=i or keys[i]==keys[j]:continue
            population+=1
            if value>=.85:past.append([i,j,round(float(value),6)])
            if new[j]>=.85:current.append([i,j,round(float(new[j]),6)])
    assert population==previous['checked'] and past==previous['review']
    assert current==[r for r in past if not target.intersection(r[:2])]
    print('art54 population',population,'before',len(past),'after',len(current))
    audit=dict(checked=count,review=flag,nearest=nearest,same=same,pairs=pairs)
    print('pairs',count,'ages',same,'closest',max(nearest.values(),key=lambda t:t[1]))
    path=d/'audit.json'
    if '--record' in sys.argv:path.write_text(json.dumps(audit,separators=(',',':'))+'\n')
    else:assert load(path)==json.loads(json.dumps(audit))
