"""Run from root with python3 -B docs/verification/world-227/check.py."""
from pathlib import Path
import json
import sys

sys.path.insert(0,'source')
from remake import world_campaign as world
from remake.session import CampaignSession
from remake.strategic_ai import StrategicAI

def check(path):
    session = CampaignSession([path],record_journal=False)
    base = session.game.catalog
    ordinary = set(base.data['active_cities'])
    assert not ordinary.intersection(world.SITES)
    args = dict(faction='observer',seed=2026,full_world=True,disaster_rules_version=18)
    view = session.command('new',args,0)
    state = session.game.state
    assert set(state.cities)==ordinary.union(world.SITES)
    assert {k:state.cities[k].owner for k in world.SITES}==world.OWNERS
    info = view['catalog']
    palette = info['faction_colors']
    assert len(set(palette.values()))==len(palette), (path,'duplicate colors')
    assert info['world_pack']['faction_colors'].items() <= palette.items()
    for k,v in info['world_pack']['faction_resources'].items():
        assert info['faction_resources'][k]==v,(path,k,info['faction_resources'][k],v)
    game = session.game
    with game._strategy_routes():
        ai = StrategicAI(game,state)
        allowed = {key:set(ai.attack_approaches(key)) for key in world.REALMS}
        assert all(ids <= world.SITES.keys() for ids in allowed.values())
    save = session.export_save(compact=True)
    session.load_save(save,session.revision)
    assert session.export_save(compact=True)==save
    row = dict(scenario=path.stem,base=len(ordinary),full=len(state.cities),
               owners=len(world.REALMS),soldiers=state.soldiers['initial'])
    if path.stem in ('190-01','208-10'):
        attacks=set()
        for _ in range(4):
            session.command('observe_turn',{},session.revision)
            for m in session.game.state.extension['travel']['marches']:
                if m['kind']=='attack' and m['owner'] in world.REALMS:
                    assert m['target'] in world.SITES
                    attacks.add((m['source'],m['target']))
        assert attacks
        row['attacks']=sorted(attacks)
    print(json.dumps(row,sort_keys=True,separators=(',',':')),flush=True)

if __name__=='__main__':
    paths=sorted(p for p in Path('game/data/campaigns').glob('*.json') if p.name!='index.json')
    assert len(paths)==29
    for path in paths:
        check(path)
