"""First month of the player-facing rules for both policy variants, one campaign at a time."""
import gc
import json
import sys
from pathlib import Path
from time import perf_counter
from openings import catalogs
from remake.session import CampaignSession

rules = json.loads(Path('docs/verification/map-567/rules.json').read_text())


def observe(path):
    session = CampaignSession([path],record_journal=False)
    for mode in (3,4):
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
            print(path.stem,mode,turn,len(cities),len(set(c.owner for c in cities)),len(projects),
                  sum(c.grain for c in cities),sum(c.grain == 0 for c in cities),sum(c.reserves for c in cities),
                  sum(o.troops for o in state.officers.values() if o.alive),
                  len(state.extension['logistics']['convoys']),state.rng.draws,elapsed,
                  len(military),sum(projects[k]['kind']=='front' for k in military),
                  sum(spirits[k].get('garrison_spirit',100) for k in military),sep='\t',flush=True)
        saved = session.export_save(compact=True)
        session.load_save(saved,session.revision)
        assert session.export_save(compact=True) == saved
        gc.collect()


if __name__ == '__main__':
    print('date','mode','turn','cities','owners','projects','grain','empty','reserves','troops',
          'convoys','draws','ms','military','front','military_spirit',sep='\t',flush=True)
    for path in catalogs():
        if not sys.argv[1:] or path.stem in sys.argv[1:]:
            observe(path)
