"""Run a player campaign with withdrawals, including saves around 200-10."""
import sys
from pathlib import Path

from test_remake_civil_staff_campaign import CivilStaffCampaignTests
from test_remake_dated_events import Headless, Catalog
from test_remake_historical_campaigns import HistoricalCampaignTests

seed = int(sys.argv[1])
faction = sys.argv[2] if len(sys.argv) > 2 else 'wei'
game = Headless(Catalog(Path('game/data/campaigns/200-01.json')))
game.command('new', dict(faction=faction, seed=seed), 0)
step = CivilStaffCampaignTests().step
withdraw = HistoricalCampaignTests().finish_pending_battles
print('faction seed turn year month day hefei governor receipt Liu_faction Liu_station Runan')
for t in range(28):
    s = game.state
    city = s.cities['hefei']
    receipt = s.extension['dated_events'].get('hefei')
    governor = s.extension['treasury']['cities']['hefei']['governor']
    posting = [k for k, c in s.cities.items() if 955 in c.roster.officer_ids]
    if s.day == 1 or t == 26:
        print(faction, seed, t, s.year, s.month, s.day, city.owner, governor, receipt,
              s.officers[955].faction_id, posting, s.cities['runan'].owner, flush=True)
    if t < 27:
        assert city.owner == 'neutral' and receipt is None
    if t == 26:
        if faction == 'wei':
            assert s.cities['runan'].owner != 'wei' and 'runan' not in posting
            old_posting = posting
        else:
            assert s.cities['runan'].owner == 'wei' and posting == ['runan']
    if t in (26, 27):
        save = game.export_save()
        game.load_save(save, game.revision)
        assert game.export_save() == save
    if t < 27:
        step(game)
        withdraw(game)
if faction == 'wei':
    assert receipt == 'unavailable' and city.owner == 'neutral' and governor is None
    assert posting == old_posting
else:
    assert receipt == 'established' and city.owner == 'wei' and governor == 955
    assert posting == ['hefei']
