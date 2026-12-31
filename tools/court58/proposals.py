"""Generate a local-only player fixture with one employed, unmarried adult clerk."""
import json
from pathlib import Path
from remake import civil_staff, family_ai, grain_units
from remake.session import CampaignSession

options = json.loads(Path('docs/verification/kin54/options.json').read_text())[1]
session = CampaignSession([Path('game/data/campaigns/208-10.json')], record_journal=False)
session.command('new',dict(options, seed=2026, faction='wei'),0)
game = session.game
state = game.state
with grain_units.using(state):
    for _ in range(50):
        person = civil_staff.new_candidate(game,state,'wei')
        if person['gender']=='female' and civil_staff.age_at(person,civil_staff.month_index(state))>=17:
            civil_staff.employ(game,state,state.cities['wei'],person)
            break
    proposals = family_ai.clerk_orders(game,state)
    assert proposals
    print(proposals[0])
    city = state.cities[proposals[0]['city']]
    city.gold = 0
    game.validate(state)
    assert session.view()['catalog']['marriage_advice']==family_ai.clerk_orders(game,state)
save=session.export_save(compact=True)
session.load_save(save,session.revision)
assert session.export_save(compact=True)==save
Path('build/court58/player.tk2.json').write_text(json.dumps(save,ensure_ascii=False,separators=(',',':')))
