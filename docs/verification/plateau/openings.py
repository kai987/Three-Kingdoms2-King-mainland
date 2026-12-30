"""Exercise all three new players and verify the preceding save catalogue."""
from pathlib import Path

from remake.session import CampaignSession
from remake import world_campaign

old = Path(__file__).parent.parent/'menus-kushan'/'openings.txt'
expected = {key: sha for key, _, _, sha in (line.split() for line in old.read_text().splitlines())}
assert len(expected) == 29
for key, version4 in expected.items():
    session = CampaignSession([Path('game/data/campaigns')/(key+'.json')], record_journal=False)
    base = session.game.catalog
    assert world_campaign.identity(base.sha256, 4) == version4
    catalog = session.world_catalog(base)
    for place in ('huangzhong','liangshao','zhangzhung'):
        realm = 'realm_' + place
        session.command('new', dict(faction=realm, full_world=True, seed=3127), session.revision)
        state = session.game.state
        assert state.player == realm and state.cities[place].owner == realm
        assert len(state.cities[place].roster.officer_ids) == 2
        assert len(state.cities) == len(base.data['active_cities']) + 54
        save = session.export_save(compact=True)
        session.load_save(save, session.revision)
        assert session.game.catalog is catalog
        assert session.export_save(compact=True) == save
    print(key, len(state.cities), catalog.sha256, flush=True)
