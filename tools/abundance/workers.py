"""Distinguish the crew, ration and wage checks for the one flagged pilot."""
from pathlib import Path
import sys

sys.path[:0]=['tools/tax-long','tools/fiscal']
import run
import report
from remake import fiscal, industry, mining, payroll, tax_service

assert Path(fiscal.__file__).resolve().is_relative_to(Path('build/abundance/base').resolve())
original = tax_service.shift
records = []


def shift(state,city,row,allocation):
    if city.owner!='wu' or not 69<=state.turn<=75:
        return original(state,city,row,allocation)
    grain = city.grain-fiscal.MONTHS*payroll.monthly_due(state,city)['grain']
    mines = industry.pool(state)['mining']
    jobs = []
    for site,staffed in allocation['sites'].items():
        mine = mines[site]
        if 'left' not in mine:
            continue
        plan = mining.project(site,mine['level'])
        jobs.append(dict(site=site,staffed=staffed,workers=plan['workers'],grain=grain,
                         required=500+plan['grain'],deposit=mine['deposit'],left=mine['left'],
                         full=fiscal.wages(plan['workers'],mine['left'])))
        if staffed and grain>=500+plan['grain']:
            grain-=plan['grain']
    result=original(state,city,row,allocation)
    if row['shift']['short']:
        records.append(dict(turn=state.turn,city=city.id,owner=city.owner,
                           shift=row['shift'].copy(),jobs=jobs))
    return result


tax_service.shift=shift
key='201-05'
run.OUT = Path('build/abundance/workers')
run.PLAN['options'].update(seed=20810,fiscal_balance=2)
assert not run.run(5,Path('game/data/campaigns')/(key+'.json'))
doc = report.compare.read(run.OUT/'5'/(key+'.json.gz'),5,key,180)
assert doc==report.compare.read(Path('build/abundance/raw/final/20810/5/201-05.json.gz'),5,key,180)
assert sum(r['shift']['short'] for r in records)==sum(v[12] for f in doc['rows'] for v in f[3].values())
report.write(run.OUT/'trace.json',dict(save=doc['save'],records=records))
