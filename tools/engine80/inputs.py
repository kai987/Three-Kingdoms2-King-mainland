"""Generate paired inputs with the release campaign, before timing either build."""
import gzip
import json
import sys
from pathlib import Path

from remake.session import CampaignSession, configure_game_process

V = Path('docs/verification/engine80')
CASES = [('209-06', 18402, 99), ('200-01', 2026, 180)]


def session(index, new=False):
    name, seed, target = CASES[index]
    configure_game_process()
    s = CampaignSession([Path(f'game/data/campaigns/{name}.json')], record_journal=False)
    if new:
        options = json.loads((V / 'options.json').read_text())
        s.command('new', dict(options, faction='observer', difficulty='normal',
                              lifespan='historical', seed=seed), 0)
    else:
        s.load_save(json.loads(gzip.decompress((V/f'turn{target}.json.gz').read_bytes())), s.revision)
    return s


if __name__ == '__main__':
    i = int(sys.argv[1])
    s = session(i, new=True)
    target = CASES[i][2]
    while s.game.state.turn < target:
        if s.game.state.turn % 12 == 1:
            print(s.game.state.turn, flush=True)
        s.command('observe_turn', {}, s.revision)
    raw = json.dumps(s.export_save(compact=True), separators=(',', ':')).encode()
    (V/f'turn{target}.json.gz').write_bytes(gzip.compress(raw, mtime=0))
    assert session(i).game.state.turn == target
    print('Reloaded', target, flush=True)
