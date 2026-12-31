"""Observe the actual assassination and survival paths, including save round trips."""
from pathlib import Path
import json
from remake.session import CampaignSession
for life in ('historical','none'):
    for ix, rules in enumerate(json.load(open('docs/verification/kin54/options.json'))):
        s=CampaignSession([Path('game/data/campaigns/200-01.json')], record_journal=False)
        s.command('new',dict(rules, faction='observer',seed=2026,lifespan=life),0)
        last=None
        for t in range(29):
            g=s.game
            st=g.state
            c=st.cities['hefei']
            row=(st.officers[556].alive,c.owner,c.roster.officer_ids[:],st.extension['dated_events'].get('hefei'))
            if life=='none' or t<10:
                assert row[:2]==(True,'wu')
            elif t<27:
                assert row[:2]==(False,'neutral')
            else:
                assert row==(False,'wei',[955],'established')
            if row!=last or t in (9,12,27):
                print(life,ix,t,st.month,st.day,row,flush=True)
                last=row
                save=s.export_save(compact=True)
                s.load_save(save,s.revision)
                assert s.export_save(compact=True)==save
            if t<28:
                s.command('observe_turn',{},s.revision)
