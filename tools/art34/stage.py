"""Run the same independent gates for each completed plate and collect retry IDs."""
import json
from pathlib import Path
import subprocess
import sys
from collections import Counter

work=Path('build/art34')


def stage():
    ready = sorted(f.stem for f in (work/'raw').glob('*.png') if not (work/'trials'/(f.stem+'.json')).exists())
    if ready:
        subprocess.run(['node','tools/art34/crop.cjs',*ready],check=True)
        subprocess.run([sys.executable,'-B','tools/art34/measure.py',*ready],check=True)


def summary():
    trials={}
    for report in sorted((work/'trials').glob('*.json')):
        trials.update(json.loads(report.read_text()))
    best={}
    for k,row in trials.items():
        if not row['issues'] and row['person'] not in best:
            best[row['person']]=k
    # A reviewed retake may supersede an eligible first pass. Never waive a threshold.
    for person, candidate in json.loads(Path(__file__).with_name('reviewed.json').read_text()).items():
        if candidate in trials:
            assert trials[candidate]['person'] == person and not trials[candidate]['issues']
            best[person] = candidate
    retry = {}
    for key,trial in trials.items():
        who=trial['person']
        if who not in best:
            retry[who]=[key,trial['issues']]
    print(len(trials),'candidates',len(best),'pass,',len(retry),'retry,',1139-len(best)-len(retry),'unattempted')
    print(Counter(r for key,issues in retry.values() for r in issues))
    (work/'best.json').write_text(json.dumps(best,indent=1)+'\n')
    (work/'retry.json').write_text(json.dumps(retry,indent=1)+'\n')
    return retry


if __name__=='__main__':
    stage()
    retry=summary()
    if len(sys.argv)>1:
        prefix=sys.argv[1]
        assert len(prefix)==1 and prefix>'p'
        pages=work/f'pages-{prefix}.json'
        assert not pages.exists() and retry
        keys=list(retry)
        batch={f'{prefix}{j//12+1:03}':keys[j:j+12] for j in range(0,len(keys),12)}
        pages.write_text(json.dumps(batch,indent=1)+'\n')
        subprocess.run(['node','tools/art34/prepare.cjs',str(pages)],check=True)
