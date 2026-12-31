"""Exercise actual new campaigns or a pre-change save with the same manifest."""
from pathlib import Path
import json
import sys

from remake.session import CampaignSession

root = Path('build/kin51')
for index, rules in enumerate(json.loads(Path('build/realm47/options.json').read_text())):
    path = root / f'old{index}.json'
    session = CampaignSession([Path('game/data/campaigns/200-01.json')], record_journal=False)
    session.command('new', dict(rules, faction='wei', seed=2026), 0)
    if '--baseline' in sys.argv:
        path.write_text(json.dumps(session.export_save(compact=True)))
        continue
    for old in [False, True]:
        if old:
            saved = json.loads(path.read_text())
            session.load_save(saved,session.revision)
            assert session.export_save(compact=True) == saved
        game = session.game
        city = game.state.cities['hefei']
        person = game.catalog.ids['san14-candidate-0956']
        towns = [k for k,c in game.state.cities.items() if person in c.roster.officer_ids]
        treasury = game.state.extension['treasury']['cities']['hefei']
        assert treasury['governor'] == (None if old else person)
        assert treasury['governor_mode'] == ('auto' if old else 'historical')
        print(json.dumps(dict(world=bool(index), old=old, owner=city.owner, posts=towns,
                              governor=treasury['governor'], liu=person,
                              force=game.state.officers[person].troops)))
        assert towns == (['runan'] if old else ['hefei'])
        assert city.owner == ('neutral' if old else 'wei')
