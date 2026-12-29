"""Measure the selected native chips and verify the transition from art37 to art39."""
import re
import shutil
from audit import (sys,json,Path,np,scan,B,D,read,put,sha,audit,plan,rows,old,
                   ids,keys,components,edges)

def register(installed):
    # art37 predates the first replacement of a later ceremonial costume.
    sys.path.insert(0,'tools/art37')
    from registry import update
    update({p:t for p,t in installed.items() if t['group']!='laterRoyal'})
    def later(m):
        data=json.loads(m[1])
        for t in installed.values():
            if t['group']=='laterRoyal':
                assert 'laterCeremony' in data[t['key']]
                data[t['key']]['laterCeremony']=t['side']
        return 'globalThis.CourtCostumes=Object.freeze('+json.dumps(data,separators=(',',':'))+');'
    path=Path('game/officer-paintings.js')
    data,n=re.subn(r'globalThis\.CourtCostumes=Object\.freeze\((\{.*?\})\);',later,path.read_text())
    assert n==1
    path.write_text(data)

def main():
    install='--install' in sys.argv
    assert install != ('--check' in sys.argv)
    baseline,candidates,sheets=audit()
    assert set(sheets)=={f.stem for f in (D/'prompts').glob('*.txt')}=={f.stem for f in (B/'raw').glob('*.png')}
    chosen=read(D/'selection.json')
    matrix=baseline.copy()
    installed={}
    index={}
    for source in chosen:
        i,t,v=candidates[source]
        assert 'fail' not in t and i not in index and 1<=t['passes']<=2,(source,t)
        index[i]=source
        r=rows[i]
        assert t['sha']!=old[i] and t['side']>=plan['limits']['side']
        installed['/'+r['path']]=dict(t,key=r['key'],group=r['group'],source=source,old=old[i],
                                      match=round(float(baseline[i]@v),6))
        matrix[i]=v
    assert set(index)==ids|{4,7,11,12,1261} and len(installed)==47
    for page in sheets.values():
        for key,t in page['cells'].items():
            t['state']='selected' if key in chosen else 'rejected' if 'fail' in t else 'alternate'
    def score(a,b,M):return round(float(M[a]@M[b]),6)
    def pair(a,b):return dict(a=a,b=b,before=score(a,b,baseline),after=score(a,b,matrix))
    comp={i:next(iter(set(plan['keep'])&group)) for group in components for i in group}
    changes=[dict(pair(a,b),n=n,keep=comp.get(a),kin=n in plan['kin'])
             for n,(a,b) in edges.items()]
    checks,alerts,nearest=0,[],{}
    same=[]
    for a in sorted(index):
        sim=matrix@matrix[a]
        nearest[a]=next(int(i) for i in np.argsort(-sim) if rows[i]['key']!=rows[a]['key'])
        for b,r in enumerate(rows):
            if b==a or (b in index and b<a):continue
            if r['key']==rows[a]['key']:
                same.append(pair(a,b))
                continue
            checks+=1
            if sim[b]>=plan['limits']['review']:alerts.append(pair(a,b))
    report=dict(count=len(index),changedPeople=len({rows[i]['key'] for i in index}),
                faces=len(keys),components=len(components),pairs=changes,checked=checks,review=alerts,
                same=same,closest=[pair(i,j) for i,j in nearest.items()])
    print('review',checks,alerts,'same',same)
    print('pairs',[(rows[t['a']]['name'],rows[t['b']]['name'],t['before'],t['after']) for t in changes if not t['kin'] and t['after']>=t['before']])
    for i,r in enumerate(rows):
        p=Path('game')/r['path']
        if i in index:
            latest=installed['/'+r['path']]['sha']
            assert sha(p) in ([old[i],latest] if install else [latest]),p
        else:assert sha(p)==old[i],p
    for name,obj in [('sheets',sheets),('installed',installed),('report',report)]:
        p=D/(name+'.json')
        if install:put(p,obj)
        else:assert read(p)==obj,name
    if install:
        for i,s in index.items():
            shutil.copyfile(B/'chips'/(s+'.webp'),Path('game')/rows[i]['path'])
        register(installed)
    print('Validated',len(rows),'assets and',len(installed),'replacements')

if __name__=='__main__':
    try:main()
    finally:scan.model.detector.close()
