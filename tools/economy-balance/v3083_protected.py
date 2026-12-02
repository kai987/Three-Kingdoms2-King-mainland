"""Positive timing controls: deliberately make one protected order wait a turn."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from v3083_cases import events, fork, read, write


def stress(job):
    path, folder, output = job
    pair=read(path)
    c=pair['certificate']
    ident=c['order']
    orders,_,_,expected=events(folder,[ident])
    saved=read(path.parent/f"turn-{c['turn']}.json.gz")
    alt=fork(saved,c['scenario'],orders[ident],ident,expected,pair['control']['end_turn'],True,force_wait=True)
    assert alt['decision']==pair['control']['decision']
    proof=pair['protected_meal']
    def gap(arm):
        match=next((m for m in arm['target_meals'] if m[0]==proof['tick']),None)
        return None if match is None else match[3]
    result=dict(case=path.parent.name,order=ident,turn=c['turn'],city=c['city'],tick=proof['tick'],
                receipt_needed=proof['missing_without_receipt'],control_gap=gap(pair['control']),
                candidate_gap=gap(pair['candidate']),forced_wait_gap=gap(alt),forced_wait=alt)
    destination=output/path.parent.name
    destination.mkdir(exist_ok=True,parents=True)
    write(destination/path.name,result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['cases','prior81','prior82','output']:
        p.add_argument(key,type=Path)
    a=p.parse_args()
    files=sorted(a.cases.glob('*/protected-*.json'))
    assert len(files)==14
    jobs=[]
    for f in files:
        c=read(f)['certificate']
        archive=a.prior82 if c['seed'] in ('82300867','82300893') else a.prior81
        jobs.append((f,archive/'raw'/c['stage']/f.parent.name/'308',a.output))
    with ProcessPoolExecutor(max_workers=5) as pool:
        list(pool.map(stress,jobs))
