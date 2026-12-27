"""Account-level diagnostics across the five frozen examples, on the committed control."""
import json,sys
from pathlib import Path
sys.path[:0]=['tools/tax-long','tools/fiscal']
import run,report
from remake import grain_flow,payroll
seed,key=sys.argv[1].split('/')
assert Path(grain_flow.__file__).resolve().is_relative_to(Path('build/grain-security/base').resolve())
run.OUT=Path('build/grain-security/diagnosis')/seed
run.PLAN['options'].update(seed=int(seed),fiscal_balance=3)
original=grain_flow.balance
records=[]
by={}
pay=payroll.pay_city
def checked(state,city,*args):
    receipts=pay(state,city,*args)
    for r in receipts.values():
        if r['gold_paid']==r['gold'] and r['grain_paid']==r['grain']:
            continue
        row=by.setdefault(city.id,[0,0,0])
        row[0]+=1
        row[1]+=r['gold']-r['gold_paid']
        row[2]+=r['grain']-r['grain_paid']
    return receipts
payroll.pay_city=checked

def watch(game,state):
    original(game,state)
    for k,acc in state.extension['taxation']['cities'].items():
        f=acc['flow']
        city=state.cities[k]
        meal=state.extension['food']['cities'][k]['meal']
        if f['due'] or f['repaid'] or k in by or meal.get('missing'):
            due=payroll.monthly_due(state,city)
            records.append([state.turn,state.month,k,city.owner,city.gold,city.grain,due['gold'],due['grain'],
                         f['due'],f['repaid'],f['ordered'],meal.get('need',0),meal.get('missing',0),*by.get(k,[0,0,0])])
    by.clear()
grain_flow.balance=watch
assert not run.run(5,Path('game/data/campaigns')/(key+'.json'))
file=Path('5')/(key+'.json.gz')
doc=report.compare.read(run.OUT/file,5,key,180)
assert doc==report.compare.read(Path('docs/verification/grain-flow/raw/final')/seed/file,5,key,180)
fields='turn month city owner gold grain salary foodPay debt repaid ordered need missing unpaid lackGold lackGrain'.split()
(run.OUT/(key+'.json')).write_text(json.dumps(dict(fields=fields,rows=records,save=doc['save']),separators=(',',':'))+'\n')
print('verified',seed,key,len(records))
