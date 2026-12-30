"""Check the original v1 campaign identities separately from live limits."""
from hashlib import sha256
import json
from pathlib import Path
from remake import facilities, treasures
from remake.session import CampaignSession

base = Path('game/data/campaigns')
for path in sorted(base.glob('[0-9]*.json')):
    raw = path.read_bytes()
    catalog = json.loads(raw)
    a,b = catalog['treasury_rules'],catalog['facility_rules']
    assert (a['city_cap'],b['preparedness_cap'])==(99,99)
    assert a==treasures.RULES
    assert b==facilities.RULES
    print(path.name,sha256(raw).hexdigest())

session = CampaignSession([base/'194-06.json'],record_journal=False)
session.command('new',dict(seed=18402,faction='observer'),0)
game = session.game
assert facilities.view(game,game.state)['rules']['preparedness_cap']==100
assert treasures.view(game,game.state)['rules']['city_cap']==100
print('live treasury and preparedness caps',100,100)
