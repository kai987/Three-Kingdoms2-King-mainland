import sys,runpy
from remake import city_development as cd, fiscal, payroll
execute=cd.execute
def audit(game, state, order, owner, **kw):
    f = sys._getframe(1)
    try:
        return execute(game,state,order,owner,**kw)
    except Exception:
        c=state.cities[order['city']]
        print('ERROR',state.turn,order,owner,'gold',c.gold,'floors',fiscal.floors(state,c),'due',payroll.monthly_due(state,c),'committed',fiscal.commitments(state,c),'offer',cd.quote(game,state,c.id,order['actor'],order['kind'],owner,absent=kw.get('batch_absent')))
        if f.f_code.co_name=='auto_turn':
            v=f.f_locals
            print('PLAN',v['floors'].get(c.id),{k:v.get(k) for k in ['budget','fee','modern','gold_floor','project']},(v.get('budgets') or {}).get(c.id,{}).get('wage_gold'))
        raise
cd.execute=audit
runpy.run_path('tools/grain33/run.py')['one']('build/grain33/diagnostic','rotation','200-01',18402)
