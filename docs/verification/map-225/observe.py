"""AI with the shipped defaults, no injected orders, same seed on each opening."""
from pathlib import Path
from check import RULES, SEED
from remake.session import CampaignSession
from remake.world_campaign import SITES

def simulate(name,n):
    s=CampaignSession([Path('game/data/campaigns')/(name+'.json')],record_journal=False)
    s.command('new',dict(**RULES,full_world=True,faction='observer',seed=SEED),0)
    g=s.game
    for i in range(n):
        s.command('observe_turn',{},s.revision)
        state=g.state
        print(name,state.turn,[(r['source'],r['target']) for r in state.extension['travel']['marches'] if r['target'] in SITES],{k:state.cities[k].owner for k in SITES if state.cities[k].owner!='neutral'},flush=True)
        if name=='190-01':
            assert state.cities['linyi'].owner==('shi_xie' if i==2 else 'neutral')
            assert sum(r['source']=='rinan' and r['target']=='linyi'
                       for r in state.extension['travel']['marches'])==int(i<2)
        save=s.export_save(compact=True)
        s.load_save(save,s.revision)
        g=s.game
        assert save==s.export_save(compact=True)
for name,n in [('190-01',3),('225-07',6),('235-01',3)]:
    simulate(name,n)
