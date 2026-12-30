"""Install approved drawings by existing ID and rebuild compact crop metadata offline."""
from pathlib import Path
import hashlib,json,re,shutil
from alignment import aligned,frame,measure
from check import b,d,before,inspect,valid

def save(path,records):
    path.write_text(json.dumps(records,ensure_ascii=False,indent=1)+'\n')

def emit_frames(rows):
    source=Path('game/officer-paintings.js')
    text=(b/'input'/source).read_text()
    head,rest=text.split('globalThis.PortraitFraming=Object.freeze({')
    main,dated=rest.split('globalThis.PortraitLater=Object.freeze({')
    css=Path('game/portraits.css')
    style=(b/'input'/css).read_text()
    extra=set()
    for item in rows:
        x,y,w,m=item['frame']
        key=re.escape(item['id'])
        replacement=','.join(map(str,(x,y,w,m)))+']'
        if '/later/' in item['path']:
            dated,n=re.subn(r'("'+key+r'":\[\d+,\d+,)[\d,]+\]',lambda r:r[1]+replacement,dated)
        else:
            main,n=re.subn(r'("'+key+r'":\[)[\d,]+\]',lambda r:r[1]+replacement,main)
        assert n==1, item
        for axis,value in [('x',x),('y',y),('crop','s'+str(w))]:
            selector=f'img[data-face-{axis}="{value}"]'
            if selector not in style:
                rule=(f'--face-half:{w/20:g}%;--face-zoom:{1000/w:.10f}' if axis=='crop' else
                      f'--face-{axis}:{value/10:g}%')
                extra.add(selector+'{'+rule+'}')
    source.write_text(head+'globalThis.PortraitFraming=Object.freeze({'+main+
                      'globalThis.PortraitLater=Object.freeze({'+dated)
    if extra:css.write_text(style.rstrip()+'\n\n/* Reframed portraits, horizontal limit 25 degrees */\n'+'\n'.join(sorted(extra))+'\n')

def prepare(scores):
    poses=json.loads((b/'angles.json').read_text())
    rows=[]
    defects=[]
    for name,(kind,x,y,old,side,mirror) in before.items():
        if valid(x,y):
            assert name not in scores
            continue
        if name not in scores:
            defects.append([name,'missing'])
            continue
        key,u,v,h,rect=scores[name]
        src=b/'tiles'/(key+'.webp')
        assert hashlib.sha256(src.read_bytes()).hexdigest()==h!=old
        if not valid(u,v):
            defects.append([key,name,'angle',u,v])
            continue
        p=aligned(poses[h])
        if kind in ('kin','local','court/people'):
            if any(not (.10<p[i]<.90 and 0<p[i+1]<1) for i in (7,9,11,13,15,17,19)):
                defects.append([key,name,'visible'])
            continue
        crop=frame(p)
        offset,margin=measure(p,crop)
        if offset>.05 or margin<0:
            defects.append([key,name,'frame',float(offset),float(margin)])
        identity=Path(name).stem+('@royal' if '/imperial/' in name else '')
        rows.append(dict(id=identity,path=name[4:],frame=crop+[int(mirror)],
                         side=side,sha=h,offset=round(float(offset),6),margin=round(float(margin),6)))
    return rows,defects

if __name__=='__main__':
    import sys
    scores=inspect()
    rows,issues=prepare(scores)
    print('Selected',len(scores),'frames',len(rows),'open',len(issues))
    print([r for r in issues if r[1]!='missing'][:20])
    save(b/'issues.json',issues)
    if '--apply' in sys.argv:
        assert len(scores)==804 and not issues
        previous=d/'installed.json'
        prior=json.loads(previous.read_text()) if previous.exists() else {}
        for name,(key,_,_,h,_) in scores.items():
            assert hashlib.sha256(Path(name).read_bytes()).hexdigest() in (before[name][3],h,prior.get(name,[None]*4)[3])
        for name,(key,*_) in scores.items():shutil.copyfile(b/'tiles'/(key+'.webp'),name)
        emit_frames(rows)
        save(d/'frames.json',rows)
        save(d/'installed.json',scores)
