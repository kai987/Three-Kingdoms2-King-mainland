"""Aim at the old eye, chin and hair heights from within the original painted inset."""
from evaluate import b,d,base,read,save,alignment,scan,run,measure
import subprocess
def prepare():
    offsets={}
    pale=read(d/'headwear.json')
    for f in sorted((b/'scores').glob('*.json')):
        if (b/'framed'/f.name).exists():continue
        h=read(b/'cuts'/f.name)['height']
        dest=offsets[f.stem]={}
        for key,t in read(f).items():
            if t.get('reason','') not in ('','chin') or t['id'].startswith('clerk-'):continue
            if key in pale:
                assert t['start']+2 <= pale[key] <= t['top']
                if t['top']!=pale[key]:dest[key]=pale[key]
                continue
            if all(t['drift'][k]<=5.48 for k in ('gap','eyes','chin')) and 'reason' not in t:continue
            ident=t['id']
            before,_=measure(b/'old'/(ident+'.webp'),base[ident]['h'],False)
            goal=round(sum(t[k]-before[k] for k in ['eyes','chin'])/2)
            # Leave a safety pixel around both headroom thresholds.
            lower=max(t['start']+2-t['top'],t['gap']-26)
            upper=min(t['gap']-15,(int(key[-2:])-1)//4*362+362-276-t['top'])
            if lower>upper:continue
            shift=max(lower,min(upper,goal))
            if abs(shift)>=2:dest[key]=t['top']+shift
    save(b/'offsets.json',offsets)
    subprocess.run(['node','tools/art56/frames.cjs'],check=True)
if __name__=='__main__':
    try:
        prepare()
        (b/'framed').mkdir(exist_ok=True)
        run('frames','framed')
    finally:scan.model.detector.close()
