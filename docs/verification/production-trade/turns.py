"""Real commands including transport and round trips through saves."""
from sample import start,bid,order,cf,ag
from unittest.mock import patch

def play(owner,city,source,observer):
    ss=start('observer' if observer else owner)
    def run(k,**payload):
        ss.command(k,payload,ss.revision)
    if observer:
        run('observer_control',faction=owner)
    run('strategy',**order(bid(ss.game,city,source),city))
    if observer:
        run('observer_control',faction='observer')
    with patch.object(cf,'_advance',wraps=cf._advance) as steps:
        for i in range(20):
            s=ss.game.state
            if s.turn>=4:break
            k='observe_turn' if observer else {'city':'end_turn','arrivals':'arrivals','ai':'ai'}[s.phase]
            run(k,**({'turn':s.turn} if k=='ai' else {}))
            if ss.game.state.turn!=s.turn:
                ss.load_save(ss.export_save(compact=True),ss.revision)
                now=ss.game.state
                f=cf.book(now)
                got=ag.oxen(ss.game,now,now.cities[city])['purchased']
                r=next((r for r in f['contracts'] if r['id']==1),None)
                print(city,observer,now.turn,got,f['carrier'],len(f['contracts']),len(f['history']),
                      r['elapsed'] if r else '-',r['reason'] or 'travel' if r else 'delivered',flush=True)
                if r:assert got==0
        moves=sum(c.args[-1]['id']==1 for c in steps.call_args_list)
        assert now.turn==4
        if city=='jiangxia':
            assert moves==3 and r['reason']=='battle' and r['elapsed']==20 and r['paid']==6
        else:
            assert moves==2 and not r and got==2

for owner,city,source in [('shu','jiangxia','lujiang'),('gongsun','liaodong','liaoxi')]:
    for observer in (False,True):
        play(owner,city,source,observer)
