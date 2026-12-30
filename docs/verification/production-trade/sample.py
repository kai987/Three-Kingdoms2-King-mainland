from pathlib import Path
from remake.session import CampaignSession
from remake import cattle_market as cm,cattle_routes as cr, cattle_freight as cf, agriculture as ag,domestic
import json
rules=json.loads(Path('docs/verification/map-567/rules.json').read_text())
def start(owner='shu',scenario='208-10',seed=2026):
    session=CampaignSession([Path(f'game/data/campaigns/{scenario}.json')],record_journal=False)
    session.command('new',dict(rules,seed=seed,full_world=True,faction=owner,agriculture=5,cattle_freight=True),0)
    return session
def bid(g,city,source):
    return next(b for b in cm.offers(g,g.state,g.state.cities[city]) if b['source']==source and b['amount']==2)
def order(b,city):
    return dict(action='buy_oxen',city=city,path=[s['route'] for s in b['legs']],**{k:b[k] for k in ('unit','amount','source','seller','days','fee')})
if __name__=='__main__':
 for owner,city,source in [('shu','jiangxia','lujiang'),('jin_xuan','wuling','changsha'),('gongsun','liaodong','buyeo')]:
    ss=start(owner)
    def cmd(data):
        ss.command('strategy',data,ss.revision)
        ss.load_save(ss.export_save(compact=True),ss.revision)
    g=ss.game
    print(owner,'before',bid(g,city,source),flush=True)
    if owner!='shu':
        k=city if city=='wuling' else 'xuantu'
        e=next(r for r in cr.markets(g,g.state,g.state.cities[k]) if r['source']==source)
        cmd(dict(city=k,action='open_market',**{i:e[i] for i in ('source','seller','route')}))
    q=bid(ss.game,city,source)
    print('after',q,flush=True)
    cmd(order(q,city))
    print('order confirmed',cf.book(ss.game.state),flush=True)
