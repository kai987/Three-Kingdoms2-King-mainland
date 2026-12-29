"""Real observer turns, including all ordinary validation and view work."""
import json
import sys
import time
from pathlib import Path
from unittest.mock import patch

from remake import city_economy
from remake.session import CampaignSession

plan=json.loads(Path('docs/verification/food-stages/plan.json').read_text())
rules=json.loads(Path(plan['rules']).read_text())
print('opening stage turn month persons grain meat fish waste gap_cities deficit fleets shipments extra_animals salt fishery_levels field_rations ms'.replace(' ','\t'),flush=True)
for date, turns in plan['windows'].items():
    for stage in map(int,sys.argv[1:]):
        ss=CampaignSession([Path(f'game/data/campaigns/{date}.json')],record_journal=False)
        options=dict(rules,**plan['options'])
        if stage:
            options['food']=stage
        ss.command('new',options,0)
        for tick in range(turns):
            missing=[]
            original=city_economy.settle_turn_grain
            def wrapped(game,state):
                from remake import logistics_strategy as monitor
                emit=monitor.observe
                def observe(code,*args,**kw):
                    if code=='city_meal_settled' and kw['missing_grain']:
                        missing.append(kw['missing_grain'])
                    return emit(code,*args,**kw)
                with patch.object(monitor,'observed',return_value=True),patch.object(monitor,'observe',observe):
                    return original(game,state)
            start=time.perf_counter()
            with patch.object(city_economy,'settle_turn_grain',side_effect=wrapped) as debit:
                v=ss.command('observe_turn',{},ss.revision)
                assert debit.call_count==1
            ms=round((time.perf_counter()-start)*1000)
            s=ss.game.state
            people=sum(r['population'] for r in s.extension['city_development']['cities'].values())
            f=s.extension.get('food',{})
            towns=list(f.get('cities',{}).values())
            def stored(kind):
                return sum(q['n'] for r in towns for q in r['lots'] if q['kind']==kind)
            for k,r in v['catalog']['city_labor'].items():
                assert r['other']+r['free']+sum(r['jobs'].values())==r['population']
            print(date,stage,s.turn,s.month,people,sum(c.grain for c in s.cities.values()),stored('meat'),stored('fish'),
                  sum(r['waste'] for r in towns),len(missing),sum(missing),len(s.extension['strategy_council']['fleets']),
                  len(f.get('orders',[])),sum(r['herd']-r['protected'] for r in towns),
                  sum(r['salt'] for r in towns),sum(r['level'] for r in towns),sum(r['field'] for r in towns),ms,sep='\t',flush=True)
        snap=ss.export_save(compact=True)
        ss.load_save(snap,ss.revision)
        assert snap==ss.export_save(compact=True)
