"""Paired historical network checks, from repo root with PYTHONPATH=source."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from hashlib import sha256
import json
import sys
from remake.session import CampaignSession
from remake import historic_roads as h, route_network, terrain_march

DATA=Path('game/data')
OUT=Path('docs/verification/historic-roads')
plan=json.loads(Path('docs/verification/tax-long/plan.json').read_text())
rules=json.loads(Path(plan['rules']).read_text()) | plan['options']
options=dict(rules,taxation=5,fiscal_balance=4,grain_delivery=2,households=True,
    faction='observer',operational_rules=24,realm_support=True,winter_supply=True,
    officer_bonds=True,civic_affairs=True,full_world=True,terrain_march=True)


def observer(job):
    file,seed,trial=job
    s=CampaignSession([DATA/file],record_journal=False)
    opts=dict(options,seed=seed)
    if trial:
        opts['historic_roads']=True
    s.command('new',opts,0)
    turns=[]
    for _ in range(12):
        s.command('observe_turn',{},s.revision)
        state=s.game.state
        posts=state.extension.get('strategy_council',{}).get('road_posts',{})
        turns.append(dict(turn=state.turn,posts=len(posts),stores=sum(p['grain'] for p in posts.values()),
                          stationed=sum(p['guard'] for p in posts.values()),lost=state.soldiers['lost'],
                          armies=len(state.extension['travel']['marches'])))
    state=s.game.state
    save=s.export_save(compact=True)
    s.load_save(save,s.revision)
    assert save==s.export_save(compact=True)
    assert state.day==1
    return dict(file=file,seed=seed,trial=trial,turns=turns,checksum=s.export_save()['checksum'],
        date=[state.year,state.month,state.day],towns=len(state.cities),
        gold=sum(c.gold for c in state.cities.values()),grain=sum(c.grain for c in state.cities.values()),
        armies=len(state.extension['travel']['marches']),lost=state.soldiers['lost'])


def opening(file):
    s=CampaignSession([DATA/file],record_journal=False)
    result=[]
    for full in (False,True):
        base=s.surveyed_catalog(s.world_catalog(s.game.catalog) if full else s.game.catalog)
        trial=h.apply(base)
        d=trial.data
        assert d['initial_owners']==base.data['initial_owners'] and d['links'] is not base.data['links']
        assert d['transit_control']['baxi:hanzhong:land']==['baxi','hanzhong']
        assert not set('tangluo wuguan micang qishan'.split())-set(d['road_book'])
        year,month=d['start_year'],d['start_month']
        cities=trial.active_city_ids(year,month)
        edges={r['id']:r for r in route_network.effective(d['travel_routes'],cities,year,month)
               if r['from'] in cities and r['to'] in cities}
        assert {h.TANGLUO,'jingzhao:nanyang:wuguan','baxi:hanzhong:land',h.RUXU}<=edges.keys()
        assert (h.MAONIU in edges)==((year,month)>=h.REOPEN and 'hanjia' in cities)
        assert d['road_book']['ziwu']['edges']!=d['road_book']['tangluo']['edges']
        for key in edges.keys() & h.ROADS.keys():
            r=edges[key]
            for reverse in (True,False):
                parts=terrain_march.physical((key,round(r['distance_km']*1000),r['peak_m']),reverse,month)
                assert abs(sum(n for _,n,_ in parts)-r['distance_km']*1000)<1
        result.append(dict(full=full,base=base.sha256,new=trial.sha256,edges=len(edges),
            added=sorted(edges.keys() & (set(h.NEW) | {h.RUXU}))))
    return dict(file=file,sha256=sha256((DATA/file).read_bytes()).hexdigest(),comparisons=result)


if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='observer':
        jobs=[(f,seed,trial) for f in ('campaigns/184-02.json','campaigns/234-02.json','supplements/279-11.json')
              for seed in (2026,2027) for trial in (False,True)]
    else:
        assert mode=='opening'
        jobs=[p for group in ('campaigns','supplements')
              for p in json.loads((DATA/group/'index.json').read_bytes())['catalogs']]
        assert len(set(jobs))==30
    rows=[]
    with ProcessPoolExecutor(3) as ex:
        for row in ex.map(globals()[mode],jobs):
            print(row['file'],len(rows)+1,flush=True)
            rows.append(row)
    (OUT/(mode+'.json')).write_text(json.dumps(dict(options=options if mode=='observer' else {},rows=rows),indent=2)+'\n')
