"""Confirmed two-way delivery via player and observer turns, including compact reloads."""
from unittest.mock import patch
from sample import start,cmd,ind,trade,restore


def play(observer):
    ss=start('observer' if observer else 'shu')
    def run(k,**params):
        ss.command(k,params,ss.revision)
    if observer:
        run('observer_control',faction='shu')
    q = next(v for v in ss.industry_quote('jiangxia','timber','1',str(ss.revision))['offers']
             if v['source']=='wuchang' and v['payment']=='grain')
    print('observer',observer,q,flush=True)
    cmd(ss,'jiangxia','buy',bid=q,escort=False,aid='')
    restore(ss)
    if observer:
        run('observer_control',faction='observer')
    with patch.object(trade,'advance',wraps=trade.advance) as steps:
        for i in range(24):
            s=ss.game.state
            if s.turn>=4:break
            k='observe_turn' if observer else {'city':'end_turn','arrivals':'arrivals','ai':'ai'}[s.phase]
            run(k,**({'turn':s.turn} if k=='ai' else {}))
            if ss.game.state.turn!=s.turn:
                restore(ss)
                now=ss.game.state
                p=ind.pool(now)
                paid=[r for r in p['archive'] if r['id']==1]
                print('turn',now.turn,'unit',ind.stock(p['towns']['jiangxia'],'timber'),
                      'freight',p['carrier'],'paid',paid,flush=True)
                assert len(paid)==1 and not paid[0]['returned'] and paid[0]['paid']==q['fee']
                assert paid[0]['turns']==1 and paid[0]['cash']==q['cash']
                assert ind.stock(p['towns']['jiangxia'],'timber')==4
        assert steps.call_count==3 and now.turn==4

for observer in (False,True):
    play(observer)
