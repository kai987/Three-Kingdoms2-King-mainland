"""Reproduce the 21/22 and 23/24 transitions without mutating any user save."""
import json
from pathlib import Path
from unittest.mock import patch
from test_remake_operations import start, Council
from remake import (agriculture, city_revenue, civil_staff, command_books, grain_delivery,
                    grain_units, households, industry, merchandise, operations, shipyards,
                    specialists, strategy, strategy_districts)

plan = json.loads(Path('docs/verification/navy-offices/plan.json').read_text())


def fleet(stage):
    session = start(stage)
    game = session.game
    s = game.state
    lane = strategy.lanes(game,s)[Council.route]
    a,b = (s.cities[lane[k]] for k in ('from','to'))
    council = s.extension[strategy.KEY]
    pool = industry.pool(s)
    f = strategy._new_fleet(s,a.owner,9,'barge')
    f.update(base=a.id,crew=20,sealed=False,mission='patrol',target=b.id,
             route=lane['id'],enemy=b.owner,remaining=0)
    council['fleets']['probe'] = f
    a.grain = 0
    with grain_units.using(s):
        shipyards.navy(game,s,council,None)
        protected = merchandise.patrolled(game,s,a.owner,lane['id'])
    result = dict(stage=stage, patrol=protected, report=council['reports'][-1],
                  route=lane['id'], days=lane['days'], samples=[])
    s.turn += 1
    shipyards.reset(f)
    a.grain,b.grain=20000,500
    def sample():
        with agriculture.reading_duty(game,s):
            planned=grain_delivery.snapshot(game,s,pool)(b)['incoming']
        result['samples'].append(dict(turn=s.turn, source=a.grain, target=b.grain,
             stores=f.get('provisions',0), cargo=f.get('cargo',0), incoming=planned))
    sample()
    with grain_units.using(s):
        shipyards.execute(game,s,council,pool,a,dict(action='industry',city=a.id,op='ship',
            task='sail',fleet='probe',mission='escort',route=lane['id']))
        sample()
        shipyards.navy(game,s,council,None)
        sample()
        a.grain+=8800
        s.turn+=1
        shipyards.navy(game,s,council,None)
        sample()
    return result


def family(stage):
    session=start(stage,'208-10','wei')
    def order(**args):
        session.command('strategy',dict(city='wei',**args),session.revision)
    order(action='marry',first=520,second=815)
    game=session.game
    state=game.state
    book=state.extension[households.FIELD]
    book['month']-=1
    # Force a due delivery, then test the current service boundary.
    book['couples'][0]['start']-=households.AGE*12+households.INTERVAL
    book['couples'][0]['due']=book['month']+1
    with patch.object(households,'_age',return_value=30),patch.object(civil_staff,'_seed',return_value=1):
        households.settle(game,state)
    child,=book['children']
    early=operations.command_id(state,child)
    book['children'][child]['birth']-=households.AGE*12
    book['month']-=1
    households.settle(game,state)
    households.settle(game,state)
    order(action='delegate',automatic=True,military=True,personnel=True,development='balanced')
    save=session.export_save(compact=True)
    session.load_save(save,session.revision)
    state=game.state
    city=state.cities['wei']
    row=dict(owner='wei',members=['wei'],leader=child,policy='guard',grain=0,reserve=0,objective='')
    jobs=specialists.choices(state,specialists.available(game,state,'wei'))
    return dict(stage=stage,child=child,early=early,reload=save==session.export_save(compact=True),
                district=strategy_districts.valid_row(state,'wei',row),
                command=operations.fit(state,city,child), jobs=sorted(k for k,v in jobs.items() if child in dict(v)),
                count=city.roster.officer_ids.count(child))


def mandates(stage):
    session=start(stage)
    game=session.game
    state=game.state
    c=state.cities['shujun']
    pool=industry.pool(state)
    town=pool['towns'][c.id]
    council=state.extension[strategy.KEY]
    town['stock']={'silk':4}
    before=command_books.remaining(state,'shu')
    strategy.execute(game,state,dict(city=c.id,action='industry',op='auto',allow=True))
    if stage>=24:
        operations.set_rights(state,c,'city',dict(production=True,payroll=False))
    regular=city_revenue.surplus(state,c)
    denied=city_revenue.fund_shortfall(state,c,100)
    if stage>=24:
        operations.set_rights(state,c,'city',dict(production=True,payroll=True))
    allowed=city_revenue.fund_shortfall(state,c,100)
    return dict(stage=stage,regular=regular,first=denied,second=allowed,stock=town['stock'],
        report=state.extension[operations.FIELD].get('sales',{}),
        books=before-command_books.remaining(state,'shu'))


for name,run in [('fleet',fleet),('family',family),('mandates',mandates)]:
    for stage in dict(fleet=[21,22],family=[22,23],mandates=[23,24])[name]:
        try:
            result=run(stage)
        except Exception as exc:
            result=dict(stage=stage,stop=repr(exc))
        print(json.dumps(dict(probe=name,**result),sort_keys=True),flush=True)
