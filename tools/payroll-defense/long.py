"""Supplement to the five-year wars: hold city income and borders fixed for 60 years."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,'tools/population-balance')
import run
import report

CONFIG = json.loads(Path('docs/verification/payroll-defense/family.json').read_text())
assert CONFIG['rules']==str(report.ARCHIVE/'plan.json')
assert CONFIG['arms']==report.PLAN['longArms'] and CONFIG['stage']==24
assert CONFIG['months']==report.EXTENDED['months']
run.PLAN['override']['realm_support'] = CONFIG['support']


def analyze(folder, dst):
    result = dict(stops=[], unpaired=[])
    dst.mkdir(parents=True, exist_ok=True)
    for months in (360,720):
        rows, pairs = [], []
        for case in run.CASES:
            for seed in run.PLAN['seeds']:
                cases = []
                for arm in CONFIG['arms']:
                    tag = dict(case=case,seed=seed,arm=arm)
                    path = folder/str(seed)/arm/(case+'.json.gz')
                    doc,reason=report.read(path,case,seed,arm,CONFIG['months'])
                    if reason:
                        if months==720:
                            result['stops'].append(tag | dict(reason=reason))
                        continue
                    assert doc['months']==720
                    if months==360:
                        del doc['rows'][months+1:]
                        del doc['cohorts']
                        doc['months']=months
                    cases.append(doc)
                    rows.append(tag | report.stats(doc))
                if len(cases)==2:
                    assert cases[0]['rows'][0]==cases[1]['rows'][0]
                    pairs.append(dict(case=case,seed=seed) | report.family_pair(*cases))
                elif months==720:
                    result['unpaired'].append([case,seed])
        window = dict(passed=sum(not row['fail'] for row in pairs),pairs=len(pairs))
        for arm in CONFIG['arms']:
            data=[r for r in rows if r['arm']==arm]
            if data:
                window[arm]=report.totals(data)
        result[months]=window
        report.write_csv(dst/f'family-{months}.csv',rows)
        report.write_csv(dst/f'family-{months}-pairs.csv',pairs)
        print(months,'months',window['passed'],'passed',len(pairs),'pairs')
    (dst/'family.json').write_text(json.dumps(result,indent=2)+'\n')
    return int(bool(result['unpaired']))


def trial(job):
    case,seed,arm=job
    dst = Path(sys.argv[1])
    path=dst/str(seed)/arm/(case+'.json.gz')
    if path.exists() and json.loads(gzip.decompress(path.read_bytes()))['status']=='complete':
        return 0
    return subprocess.call([sys.executable,__file__,str(dst),'one',case,str(seed),arm])


if __name__=='__main__':
    dst,mode,*args=sys.argv[1:]
    if mode=='one':
        sys.exit(run.run(dst,args[0],int(args[1]),args[2],CONFIG['months']))
    if mode=='report':
        sys.exit(analyze(Path(dst),Path(args[0])))
    assert mode=='all'
    with ThreadPoolExecutor(max_workers=int(args[0])) as pool:
        jobs = [(case,s,a) for case in run.CASES for s in run.PLAN['seeds'] for a in CONFIG['arms']]
        sys.exit(int(any(list(pool.map(trial,jobs)))))
