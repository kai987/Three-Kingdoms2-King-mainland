"""Recheck every start, save round-trip, and annual temperature response."""
from pathlib import Path
import csv, json
from remake import winter_weather as w, winter_travel, ice_routes, route_hazards
from remake.session import CampaignSession

base=Path('game/data')
cases=[base/name for folder in ('campaigns','supplements')
       for name in json.loads((base/folder/'index.json').read_text())['catalogs']]
assert len(set(cases))==30
rules=json.loads(Path('tools/map-547/rules.json').read_text())
rules['disaster_rules_version']=20
out=Path('build/m555')
with (out/'openings.tsv').open('w') as file:
    table=csv.writer(file,delimiter='\t',lineterminator='\n')
    table.writerow(('opening','month','cities','sea_eligible','unavailable','normal','drift','partial','frozen',
                    'blocked_sea','blocked_river','directions_checked','legacy_reload','new_reload'))
    for path in cases:
        session=CampaignSession([path],record_journal=False)
        for extended in (False,True):
            flags=dict(rules['weather_options'])
            if extended:flags['coastal_ice']=True
            payload=dict(rules,faction='observer',full_world=True,seed=2026,
                         difficulty='normal',lifespan='historical',weather_options=flags)
            result=session.command('new',payload,session.revision)
            game=session.game
            state=game.state
            weather=result['catalog']['weather']
            pool=state.extension[w.POOL]
            assert len(pool['ice'])==(28 if extended else 15)
            catalog={r['id']:r for r in game._known_routes(state)}
            if not extended:
                old=catalog
                seats=set(state.cities)
            else:
                assert set(state.cities)==seats
                closed=set(old)-set(catalog)
                assert closed=={k for k,r in old.items() if w.blocked(state,r)}
                assert set(catalog)<=set(old)
                grades=[sum(v['state']==g for v in pool['ice'].values()) for g in range(4)]
                eligible=set(ice_routes.SEA)&old.keys()
                successful=0
                for key in sorted(eligible):
                    r=old[key]
                    for a,b in [(r['from'],r['to']),(r['to'],r['from'])]:
                        assert route_hazards.route_allowed(game.catalog.data,r,a,b)
                        leg=route_hazards.evaluate_leg(game.catalog.data,r,a,b,state.month)
                        quote=game._quote([a,b],[leg])
                        parts=winter_travel.plan(game,quote,state)
                        assert sum(p.work for p in parts)==leg['days']*winter_travel.QUANTA
                        assert set(w.SEA_KEYS[key])=={p.reach for p in parts if p.reach in pool['ice']},(path,key,a,b,w.SEA_KEYS[key],parts)
                        assert bool(winter_travel.forecast(game,state,quote)[3])==(key in closed)
                        successful+=1
            snap=session.export_save(compact=True)
            session.load_save(snap,session.revision)
            assert snap==session.export_save(compact=True)
            assert session.view()['catalog']['weather']['ice']==weather['ice']
        table.writerow((path.stem,state.month,len(seats),len(eligible),','.join(sorted(ice_routes.SEA.keys()-eligible)),
                        *grades,sum(old[k]['mode']=='sea' for k in closed),sum(old[k]['mode']=='river' for k in closed),
                        successful,'OK','OK'))
        print(path.stem,state.month,len(eligible),grades,len(closed),successful,flush=True)
        file.flush()
        if path.stem=='208-10':
            with (out/'calendar.tsv').open('w') as days:
                rows=csv.writer(days,delimiter='\t',lineterminator='\n')
                keys=['liao:1:7','yellow:jincheng:shuofang','coast:liao','coast:rim','coast:bohai','coast:laizhou']
                rows.writerow(['month','day',*keys])
                for tick in range(1,361):
                    w.advance(game,state,tick)
                    _,m,d=w.date_at(game.catalog.data,tick)
                    grades=[pool['ice'][k]['state'] for k in keys]
                    if 5<=m<=10:assert not any(grades)
                    rows.writerow([m,d,*grades])
