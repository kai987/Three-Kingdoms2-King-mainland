"""Eight controlled monthly boundaries. No AI campaign maneuvers or synthetic stocks."""
import json
from pathlib import Path
from remake import grain_units, taxation
from remake.session import CampaignSession

plan = json.loads(Path('docs/verification/city-revenue/plan.json').read_text())
opts = json.loads(Path(plan['rules']).read_text()) | plan['options'] | plan['change']
def exercise(city):
    session = CampaignSession([Path('game/data/campaigns/234-02.json')], record_journal=False)
    session.command('new',dict(opts,faction='shu',taxation=2,disaster_cost_version=1),0)
    print(city,'month rate collected baseline retained borrowed returned civilianAid privateStock unpaid')
    borrowed = returned = 0
    for i in range(8):
        if i in (0,1,4):
            policy = dict(taxation.NORMAL,land={0:75,1:100,4:125}[i])
            session.command('strategy',dict(city=city,scope='city',action='levy',policy=policy),session.revision)
        game = session.game
        s = game.state
        r = s.extension['taxation']['cities'][city]
        opening = r['reserve']
        aid = 0
        with grain_units.using(s):
            for _ in range(3):
                old = r['aid']
                game._complete_turn(s)
                aid += r['aid'] - (old if s.day!=1 else 0)
                taxation.validate(game,s)
        r = s.extension['taxation']['cities'][city]
        q,d = r['last'],r['debt']
        borrowed += q['loan']
        returned += q['paid']
        due = d.get('principal',0)-d.get('paid',0)
        assert q['base']+q['opening']==q['accepted']-q['paid']+r['reserve']+r['aid']
        assert q['base']+opening==q['accepted']-q['paid']+r['reserve']+aid
        assert due==borrowed-returned and s.cities[city].owner=='shu'
        print(s.month,q['land'],q['accepted']-q['paid'],q['base'],q['rebate'],q['loan'],q['paid'],
              aid,r['reserve'],due,flush=True)
    return borrowed,returned

for key in ('hanzhong','yongchang','wudu','badong'):
    amounts = exercise(key)
    print(key,'borrowed and returned',*amounts,flush=True)
    if key=='hanzhong':
        # This garrison cannot safely pay the last two installments.
        assert amounts==(121,40)
