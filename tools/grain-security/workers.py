"""Replay every final campaign with a short shift. Preserve exactly the same game frames."""
import json
from pathlib import Path
import subprocess
import sys
import time

from report_security import prior, END, SEEDS, KEYS

root=Path('build/grain-security')


def one(seed,key):
    import run
    from remake import fiscal, industry, mining, payroll, tax_service
    original=tax_service.shift
    records=[]
    selected=json.loads((root/'raw/final'/seed/'flow'/(key+'.json')).read_text())
    turns={i for i,r in enumerate(selected['rows']) if r.get('missedWork')}
    def shift(state,city,row,allocation):
        if state.turn not in turns:
            return original(state,city,row,allocation)
        grain=city.grain-fiscal.MONTHS*payroll.monthly_due(state,city)['grain']
        mines=industry.pool(state)['mining']
        jobs=[]
        project=row['project']
        if project:
            jobs.append(dict(site='civic',workers=project['workers'],left=project['left'],
                        deposit=project['deposit'],full=fiscal.wages(project['workers'],project['left']),
                        staffed=allocation['jobs'].get('civic')==project['workers'],grain=0,required=0))
        for site,staffed in allocation['sites'].items():
            mine=mines[site]
            if 'left' not in mine:
                continue
            plan=mining.project(site,mine['level'])
            jobs.append(dict(site=site,staffed=staffed,workers=plan['workers'],grain=mine.get('rations',grain),
                             required=(0 if 'rations' in mine else 500)+plan['grain'],deposit=mine['deposit'],left=mine['left'],
                             full=fiscal.wages(plan['workers'],mine['left'])))
            if staffed and 'rations' not in mine and grain>=500+plan['grain']:
                grain-=plan['grain']
        result=original(state,city,row,allocation)
        if row['shift']['short']:
            records.append(dict(turn=state.turn,city=city.id,owner=city.owner,
                               shift=row['shift'].copy(),jobs=jobs))
        return result

    tax_service.shift=shift
    run.OUT=root/'workers'/seed
    run.PLAN['options'].update(seed=int(seed),fiscal_balance=4)
    dest=Path('game/data')/('supplements' if key=='279-11' else 'campaigns')/(key+'.json')
    assert not run.run(5,dest)
    file=Path('5')/(key+'.json.gz')
    doc=prior.compare.read(run.OUT/file,5,key,END)
    assert doc==prior.compare.read(root/'raw/final'/seed/file,5,key,END)
    assert sum(r['shift']['short'] for r in records)==sum(v[12] for f in doc['rows'] for v in f[3].values())
    prior.write(run.OUT/(key+'.json'),dict(save=doc['save'],records=records))
    print('verified',seed,key,flush=True)


if __name__=='__main__':
    if len(sys.argv)==3:
        one(*sys.argv[1:])
    else:
        live='--follow' in sys.argv
        seen=set()
        while True:
            for path in sorted((root/'raw/final').glob('*/flow/*.json')):
                if path in seen or path.stat().st_size==0:
                    continue
                try:
                    data=json.loads(path.read_text())
                except json.JSONDecodeError:
                    continue
                seed,key=path.parts[-3],path.stem
                if any(r.get('missedWork') for r in data['rows']):
                    subprocess.run([sys.executable,__file__,seed,key],check=True)
                seen.add(path)
            if len(seen)==len(SEEDS)*len(KEYS) or not live:
                break
            time.sleep(15)
