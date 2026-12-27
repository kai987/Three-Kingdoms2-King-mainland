"""Hash complete campaign state with the two original officials, no trade changes."""
import json
from hashlib import sha256
from pathlib import Path
from remake.session import CampaignSession

rules = json.loads(Path('docs/verification/map-567/rules.json').read_text())
for owner in ('shu','observer'):
    session = CampaignSession([Path('game/data/campaigns/208-10.json')],record_journal=False)
    session.command('new',dict(rules,faction=owner,seed=2026,full_world=True,agriculture=5),0)
    game = session.game
    for i in range(18):
        state = game.state
        raw = json.dumps(game.to_dict(),sort_keys=True,separators=(',',':')).encode()
        print(owner,state.turn,state.phase,sha256(raw).hexdigest(),flush=True)
        if state.turn==4:
            break
        k = 'observe_turn' if owner=='observer' else {'city':'end_turn','arrivals':'arrivals','ai':'ai'}[state.phase]
        game.command(k,{'turn':state.turn} if k=='ai' else {},game.revision)
    assert state.turn==4
