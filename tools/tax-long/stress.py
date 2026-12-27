"""Three months of civic work, nine months of rest. No AI moves."""
from pathlib import Path
import json
from remake import grain_units, taxation
from remake.session import CampaignSession

spec = json.loads(Path('docs/verification/tax-long/plan.json').read_text())
city = 'wenshan'


def trial(cap,census):
    opts = json.loads(Path(spec['rules']).read_text()) | spec['options'] | dict(faction='shu',taxation=5)
    ss = CampaignSession([Path('game/data/campaigns/234-02.json')],record_journal=False)
    ss.command('new',opts,0)
    game = ss.game
    game.view = lambda: {}
    key = game.state.extension['civil_staff']['cities'][city]['candidate']['id']
    game.command('hire_staff',dict(city=city,candidate=key),game.revision)
    def do(action,**kw):
        game.command('strategy',dict(city=city,action=action,**kw),game.revision)
    do('levy',scope='city',policy=dict(taxation.NORMAL,service=cap))
    data = []
    for month in range(12):
        if month<3:
            do('repair_district',workers=1200)
        if month==3 and census:
            do('census')
        for i in range(3):
            s = game.state
            with grain_units.using(s):
                game._complete_turn(s)
            taxation.validate(game,s)
            h = s.extension['city_development']['cities'][city]
            r = s.extension['taxation']['cities'][city]
            data.append(dict(turn=s.turn-1,population=h['population'],gold=s.cities[city].gold,
                             hidden=r['hidden'],work=r['shift'].copy(),restored=r['restored'] if i==2 else 0,
                             receipt=r['last'].copy() if i==2 else {}))
    return data


cases = {title:trial(*pair) for title,pair in [('hire',(0,False)),('levy',(5,False)),('audit',(5,True))]}
assert cases['audit'][:9]==cases['levy'][:9]
assert cases['hire'][8]['hidden']==0<cases['levy'][8]['hidden']
assert cases['levy'][11]['hidden']>cases['audit'][11]['hidden']==0
assert cases['hire'][8]['population']==cases['levy'][8]['population']==cases['audit'][8]['population']
print(json.dumps(cases,sort_keys=True,indent=1))
