from pathlib import Path
import json
from remake.session import CampaignSession
from remake import strategy,industry as ind, merchandise as trade

RULES=json.loads(Path('docs/verification/map-567/rules.json').read_text())

def start(owner='shu',stage=7,seed=2026,scenario='208-10'):
    ss=CampaignSession([Path('game/data/campaigns',scenario+'.json')],record_journal=False)
    ss.command('new',dict(RULES,full_world=True,agriculture=5,cattle_freight=True,
                          faction=owner,seed=seed,**({'industry':stage} if stage else {})),0)
    return ss

def cmd(ss,k,op,**kwargs):
    ss.command('strategy',dict(action='industry',op=op,city=k,**kwargs),ss.revision)
    return ind.pool(ss.game.state)

def restore(ss):
    saved=ss.export_save(compact=True)
    ss.load_save(saved,ss.revision)
    assert ss.export_save(compact=True)==saved

if __name__=='__main__':
    ss=start()
    print(ss.revision,ind.pool(ss.game.state)['stage'])
    print(ss.military_map(str(ss.revision))['council']['industry']['cities']['jiangxia']['ships'])
    for g in ('timber','silk','iron','grain'):
        q=ss.industry_quote('jiangxia',g,'1',str(ss.revision))['offers']
        print(g,len(q),q[:1])
    cmd(ss,'jiangxia','upgrade')
    restore(ss)
    ss=start('observer')
    for i in range(4):
        g=ss.game
        g.command('observe_turn',{},g.revision)
        p=ind.pool(g.state)
        print(i,g.state.turn,len(p['orders']),len(p['archive']),sum(r['spent'] for r in p['towns'].values()),flush=True)
