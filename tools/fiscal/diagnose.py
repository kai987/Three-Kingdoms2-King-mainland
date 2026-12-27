"""Locate delayed crews in a flagged run. Verify every frame, including save."""
from pathlib import Path
from report import DOC, END, STAGE, compare, write
from remake import fiscal, industry, mining, payroll, tax_service
import run

seed,key=26305,'202-06'
out=Path('build/fiscal/diagnostic')
record=[]
shift=tax_service.shift


def trace(state,city,row,allocation):
    staffed=allocation['sites'].copy()
    before=city.gold
    shift(state,city,row,allocation)
    current=row['shift']
    if not current['short']:
        return
    due=payroll.monthly_due(state,city)
    sites={}
    for k,ready in staffed.items():
        site=industry.pool(state)['mining'][k]
        if 'left' in site:
            plan=mining.project(k,site['level'])
            sites[k]=dict(left=site['left'],workers=plan['workers'],grain=plan['grain'],staffed=ready,
                          worked=allocation['sites'][k],running=site['running'])
    record.append(dict(turn=state.turn,owner=city.owner,city=city.id,gold=before,grain=city.grain,
                       keep={k:fiscal.MONTHS*n for k,n in due.items()},shift=current.copy(),sites=sites))


if __name__=='__main__':
    run.PLAN['options'].update(seed=seed,fiscal_balance=1)
    run.OUT=out
    tax_service.shift=trace
    assert not run.run(STAGE,Path('game/data/campaigns')/(key+'.json'))
    name=Path(str(STAGE))/(key+'.json.gz')
    a,b=[compare.read(path/name,STAGE,key,END) for path in (out,DOC/'raw'/'candidate'/str(seed))]
    assert a==b
    assert sum(r['shift']['short'] for r in record)==sum(v[12] for row in a['rows'][1:] for v in row[3].values())
    write(out/'engineering.json',record)
    print('verified',len(record),'delayed shifts')
