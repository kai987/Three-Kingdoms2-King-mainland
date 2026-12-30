"""Record decisions immediately before payroll while retaining actual simulation state."""
import json
import runpy
import sys
from pathlib import Path
from remake import (payroll, industry, civic_affairs, city_revenue, city_economy, fiscal, strategic_granary,
                    grain_rotation, winter_supply, grain_market, facilities, operations)

root = Path(sys.argv[1])
engine = runpy.run_path('tools/trade34/run.py')
load, pay = runpy.run_path, payroll.pay_city
def window(*args, **kwargs):
    result = load(*args, **kwargs)
    if args[0] == 'tools/perf31/run.py':
        result['engine'].PLAN['turns'] = result['PLAN']['turns'] = 48
    return result
runpy.run_path = window
def capture(state, city, previous, shortfalls):
    key = city.id
    if key in ('lingling','guiyang','changsha') and city.owner == 'shu':
        town = industry.pool(state)['towns'][key]
        row = state.extension['taxation']['cities'][key]
        out = dict(turn=state.turn, key=key, pay=payroll.monthly_due(state,city), balance=city.gold,
            held=fiscal.commitments(state, city), grain=city.grain, free=strategic_granary.available(state, city),
            stock=town['stock'], payable=grain_rotation.payable(state, city),
            sales=city_revenue.choices(state,city), stipend=row['stipend'], settled=row['settlement'],
            treasury=state.extension['city_revenue']['cities'][key], levy=row['last'],
            debt=row['flow']['due'], threatened=key in winter_supply.threatened(state),
            allowed=operations.allowed(state,city,'payroll'), roster=len(city.roster.officer_ids),
            unarmed=sum(not state.officers[i].troops for i in city.roster.officer_ids))
        print('Payroll',json.dumps(out,sort_keys=True), flush=True)
    return pay(state, city, previous, shortfalls)
payroll.pay_city = capture
engine['one'](root,'budget','209-06',18402)
