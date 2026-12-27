"""First month of the player-facing rules for both policy variants, one campaign at a time."""
import gc
import json
import sys
from pathlib import Path
from time import perf_counter
from openings import catalogs
from remake.session import CampaignSession

rules = json.loads(Path('docs/verification/map-567/rules.json').read_text())


def observe(path, modes=(3,4)):
    session = CampaignSession([path],record_journal=False)
    for mode in modes:
        session.command('new',dict(rules, faction='observer',seed=2026,full_world=True,agriculture=mode),session.revision)
        game = session.game
        month = game.state.month
        for turn in range(1, 4):
            start = perf_counter()
            game.command('observe_turn',{},game.revision)
            elapsed = round(1000*(perf_counter()-start))
            state = game.state
            cities = [c for c in state.cities.values() if c.owner!='neutral']
            projects = state.extension['agriculture']['projects']
            military = [k for k,r in projects.items() if r['kind'] in ('military','front')]
            spirits = state.extension['city_development']['cities']
            assert state.turn == turn+1 and state.month==(month if turn<3 else month%12+1)
            assert min(c.grain for c in cities) >= 0
            extra = ()
            if mode == 5:
                from remake import agriculture as ag
                public = {k:r for k,r in projects.items() if r['kind']=='civil'}
                extra = (len(public),sum(r['kind']=='civil_private' for r in projects.values()),
                         sum(ag.civil_teams(state,state.cities[k],r['level']) -
                             ag.staffed(game,state,state.cities[k],r) for k,r in public.items()),
                         sum(state.extension['agriculture'].get('market',{}).get('bought',{}).values()),
                         sum(state.extension['agriculture'].get('market',{}).get('sold',{}).values()),
                         sum(c.gold for c in cities))
            print(path.stem,mode,turn,len(cities),len(set(c.owner for c in cities)),len(projects),
                  sum(c.grain for c in cities),sum(c.grain == 0 for c in cities),sum(c.reserves for c in cities),
                  sum(o.troops for o in state.officers.values() if o.alive),
                  len(state.extension['logistics']['convoys']),state.rng.draws,elapsed,
                  len(military),sum(projects[k]['kind']=='front' for k in military),
                  sum(spirits[k].get('garrison_spirit',100) for k in military),*extra,sep='\t',flush=True)
        saved = session.export_save(compact=True)
        session.load_save(saved,session.revision)
        assert session.export_save(compact=True) == saved
        gc.collect()


if __name__ == '__main__':
    cattle = '--oxen' in sys.argv
    args = [s for s in sys.argv[1:] if s != '--oxen']
    print('date','mode','turn','cities','owners','projects','grain','empty','reserves','troops',
          'convoys','draws','ms','military','front','military_spirit',*(['official','private','unfilled','bought','sold','gold'] if cattle else []),sep='\t',flush=True)
    for path in catalogs():
        if not args or path.stem in args:
            observe(path,(5,) if cattle else (3,4))
