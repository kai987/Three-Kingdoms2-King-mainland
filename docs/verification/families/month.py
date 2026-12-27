from pathlib import Path
from remake.session import CampaignSession
import json
rules=json.loads(Path('docs/verification/map-567/rules.json').read_text())
def start(owner='shu',scenario='208-10',**opts):
 session=CampaignSession([Path(f'game/data/campaigns/{scenario}.json')],record_journal=False)
 v=session.command('new',dict(rules,faction=owner,seed=2026,full_world=True,**opts),0)
 return session,v
from remake import households as h
from remake import civil_staff as staff
from unittest.mock import patch
for observe in (True,False):
 ss,v=start('observer' if observe else 'shu',households=True)
 def run(k,**p):
    return ss.command(k,p,ss.revision)
 if observe:run('observer_control',faction='shu')
 run('strategy',city='jiangxia',action='marry',first=439,second=248)
 if observe:run('observer_control',faction='observer')
 with patch.object(h, 'settle',wraps=h.settle) as action:
    for i in range(16):
        g=ss.game;s=g.state
        if s.turn>=4:break
        k='observe_turn' if observe else {'city':'end_turn','arrivals':'arrivals','ai':'ai'}.get(s.phase)
        print(k,s.turn,s.phase,flush=True)
        if not k: break
        run(k,**({'turn':s.turn} if k=='ai' else {}))
    pool = ss.game.state.extension[h.FIELD]
    assert action.call_count==1 and ss.game.state.turn==4 and pool['month']==2506
    print(observe,action.call_count, pool,flush=True)
    ss.load_save(ss.export_save(),ss.revision)

for pair in [(95,50),(95,95),(50,50)]:
    print(pair,sum(h.abilities(i,[[x]*5 for x in pair])['intellect']>=80 for i in range(1000)))
