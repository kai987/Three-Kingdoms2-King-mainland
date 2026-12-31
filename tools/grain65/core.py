"""Core map smoke check: official command, four shifts, one month, import/export."""
from hashlib import sha256
import json
from pathlib import Path

from run import PLAN
from remake import industry, session


def run(case, options):
    ss = session.CampaignSession([Path('game/data/campaigns')/(case+'.json')], record_journal=False)
    ss.command('new', dict(options, faction='observer', seed=2026, difficulty='normal',
                           lifespan='historical', civilian_market=2), 0)
    game = ss.game
    game.view = lambda: {}
    for tick in range(4):
        game.command('observe_turn', {}, game.revision)
        assert game.state.turn == tick+2
        p = industry.pool(game.state)
        assert p['market']['version']==2 and p['last']==tick+1
    del game.view
    saved = ss.export_save(compact=True)
    ss.load_save(saved, ss.revision)
    assert ss.export_save(compact=True)==saved
    return sha256(json.dumps(saved,sort_keys=True).encode()).hexdigest()


if __name__ == '__main__':
    session.configure_game_process()
    opts = json.loads(Path(PLAN['options']).read_text())[0]
    for k in Path(PLAN['cases']).read_text().splitlines():
        if k != '279-11':
            print(k,run(k,opts),flush=True)
