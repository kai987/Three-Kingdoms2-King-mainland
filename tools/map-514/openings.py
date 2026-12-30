"""Exercise the same player/observer/session entry points as the browser."""
import json
from pathlib import Path
from unittest.mock import patch
from remake import civil_staff, grain_units, rim_sites, world_campaign as w
from remake.session import CampaignSession

out=Path('docs/verification/map-514')
root=Path('game/data')
paths=[root/p for group in ('campaigns','supplements')
       for p in json.loads((root/group/'index.json').read_text())['catalogs']]
s=CampaignSession(paths,record_journal=False)
legacy=json.loads((out/'legacy.json').read_text())
report=[]
assert len(paths)==len(legacy)==30
for index,(key,base) in enumerate(s.catalogs.items()):
    assert [w.identity(base.sha256,v) for v in (True,2,3,4,5,6)]==legacy[key]
    assert not (w.RIM & set(base.data['active_cities']))
    late=base.data['start_year']>=249
    pack=s._world_pack['late'] if late else s._world_pack
    faction='realm_balkh' if late else ('realm_taxila','realm_selenga','realm_zhangbei')[index%3]
    with patch.object(w,'expand',wraps=w.expand) as expand:
        s.preview_city(key,'balkh')
        v=s.command('new',dict(scenario=key,faction=faction,full_world=True,seed=2026),s.revision)
        c=s.game.catalog
        assert s.world_catalog(base) is c and expand.call_count==1
    t=s.game.state
    assert set(t.cities)-set(base.data['active_cities'])==set(w.SITES)
    assert len(c.data['travel_routes'])-len(base.data['travel_routes'])==92
    assert ('realm_balkh' in c.factions)==late
    assert t.player==faction
    assert all(x in t.extension['leaders'] for x in pack['initial_owners'].values())
    assert all(v['catalog']['faction_colors'][x]==p for x,p in pack['faction_colors'].items())
    assert set(c.data['initial_owners'].values()) >= set(pack['initial_owners'].values())
    pool=t.extension['civil_staff']
    next_id=pool['next_id']
    civil_staff.synchronize(s.game,t,opening=True)
    assert pool['next_id']==next_id
    rows={}
    with grain_units.using(t),s.game._strategy_routes():
        for a,b,_,_ in rim_sites.ROUTES:
            for src,dst in ((a,b),(b,a)):
                quote=s.game._travel_path(t,src,dst,t.cities[src].owner,'land',adjacent=True)
                assert quote['path']==[src,dst] and quote['days']>0 and quote['routes'][0]['id']==f'{a}:{b}:land'
    for k in rim_sites.SITES:
        city=t.cities[k]
        assert city.owner==pack['initial_owners'][k]
        assert set(city.roster.officer_ids)=={w.ROLES[k],w.ROLES[k]+1}
        clerk=pool['cities'][k]['candidate']
        assert clerk['origin']==k and clerk['portrait'].startswith('local-')
        assert all(t.officers[i].troops>0 and t.officers[i].alive for i in city.roster.officer_ids)
        rows[k]=dict(owner=city.owner,clerk=clerk['name'],portrait=clerk['portrait'],
                     troops=sum(t.officers[i].troops for i in city.roster.officer_ids))
    assert len({r['clerk'] for r in rows.values()})==14
    save=s.export_save(compact=True)
    s.load_save(save,s.revision)
    assert s.export_save(compact=True)==save
    start=dict(id=key,title=base.data['title'],year=base.data['start_year'],month=base.data['start_month'],
               fictional=bool((base.data.get('main_scenario') or {}).get('fictional')),catalog=c.sha256,
               player=faction,cities=len(t.cities),seats=rows)
    s.command('new',dict(scenario=key,faction='observer',full_world=True,seed=2026),s.revision)
    assert all(s.game.state.cities[k].owner==r['owner'] for k,r in rows.items())
    s.command('observe_turn',{},s.revision)
    assert s.game.state.turn==2
    save=s.export_save(compact=True)
    s.load_save(save,s.revision)
    assert s.export_save(compact=True)==save
    print(key,len(t.cities),faction,'OK',flush=True)
    report.append(start)
(out/'openings.json').write_text(json.dumps(report,ensure_ascii=False,separators=(',',':'))+'\n')
