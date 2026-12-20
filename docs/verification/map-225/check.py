"""Run at repo root, PYTHONPATH=source. No ROM or network required."""
from pathlib import Path
import json
import subprocess

from remake.session import CampaignSession
from remake.world_campaign import additions, SITES, ROUTES, GATEWAYS
from remake.strategic_ai import StrategicAI
from remake import grain_units

RULES = json.loads(subprocess.check_output(['node','-e',r"""
const code=require('fs').readFileSync('game/app.js','utf8').match(/function newCampaignRules\(\)\{[\s\S]*?\n\}/)[0];
console.log(JSON.stringify(Function(code+';return newCampaignRules()')()))
"""]))
SEED=2026


def check():
    standard=None
    root=Path("game/data")
    index=json.loads((root/"campaigns/index.json").read_text())
    for name in index['catalogs']:
        s=CampaignSession([root/name],record_journal=False)
        base=s.game.catalog
        scenario=base.data['id']
        first=base.sha256
        original=list(base.data['active_cities'])
        if standard is None:
            standard=s._world_pack
        assert additions(base.data)==standard, scenario
        assert len(SITES)==len(set(row[0] for row in SITES.values()))==33
        assert set(original).isdisjoint(SITES)
        assert set(base.map_cities).isdisjoint(SITES)
        args=dict(seed=SEED,faction='observer',**RULES)
        s.command('new',args,s.revision)
        assert set(original)==set(s.game.state.cities)
        ordinary=s.export_save(compact=True)
        result=s.command('new',dict(args,full_world=True),s.revision)
        g=s.game
        world=g.catalog
        assert g.state.player=='observer'
        assert world.sha256!=first and world.data['active_cities']==original+list(SITES)
        assert all(g.state.cities[k].owner=='neutral' for k in SITES)
        board=[c['id'] for c in result['catalog']['cities'] if c['id'] in g.state.cities]
        assert board[-33:]==list(SITES)
        assert len(set(board))==len(board)==len(original)+33
        assert len(world.data['travel_routes'])==len(base.data['travel_routes'])+42
        with g._strategy_routes(),grain_units.using(g.state):
            ai=StrategicAI(g,g.state)
            graph={k:{c.id for c in ai.neighbors(g.state.cities[k])} for k in set(SITES)|GATEWAYS}
            for a,b,_,_ in ROUTES:
                assert b in graph[a] and a in graph[b], (scenario,a,b)
            reached=set(GATEWAYS)
            for _ in SITES:
                reached.update(*(graph[k]&SITES.keys() for k in list(reached)))
            assert set(SITES)<=reached
        expanded=s.export_save(compact=True)
        for snapshot in (ordinary,expanded):
            s.load_save(snapshot,s.revision)
            assert s.export_save(compact=True)==snapshot, scenario
        assert first==base.sha256 and original==base.data['active_cities']
        print(json.dumps(dict(scenario=scenario,base=first,full=world.sha256,normal=len(original),
             expanded=len(board),reachable=len(reached-GATEWAYS),bidirectional=len(ROUTES),
             checksums=[v['checksum'] for v in (ordinary,expanded)])),flush=True)


if __name__=='__main__':
    check()
