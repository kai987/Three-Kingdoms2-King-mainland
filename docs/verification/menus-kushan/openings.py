"""Open each shipped full-world scenario, then reload and compare its compact save."""
from pathlib import Path

from remake.session import CampaignSession

paths = sorted(Path('game/data/campaigns').glob('[0-9]*.json'))
assert len(paths) == 29
owned = {'taxila', 'mathura', 'saketa', 'kausambi', 'pataliputra', 'campa'}
for path in paths:
    session = CampaignSession([path], record_journal=False)
    base = session.game.catalog
    session.command('new', dict(faction='realm_taxila', full_world=True, seed=3127), 0)
    catalog = session.game.catalog
    cities = session.game.state.cities
    assert len(cities) == len(base.data['active_cities']) + 51
    assert {k for k, v in cities.items() if v.owner == 'realm_taxila'} == owned
    assert all(len(cities[k].roster.officer_ids) == 2 for k in owned)
    save = session.export_save(compact=True)
    session.load_save(save, session.revision)
    assert session.game.catalog is catalog
    assert session.export_save(compact=True) == save
    print(path.stem, len(cities), base.sha256, catalog.sha256, flush=True)
