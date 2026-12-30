"""Compare the complete campaign view, save and deterministic RNG after each turn."""
import hashlib
import json
from pathlib import Path
import sys

from remake import march_core
from remake.session import CampaignSession


def fingerprint(value):
    data = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


for version in (0, 12):
    for name, seat, turns in [('190-01', 'observer', 3), ('194-06', 'observer', 3), ('190-01', 'ma_teng', 1)]:
        session = CampaignSession([Path('game/data/campaigns') / (name+'.json')], record_journal=False)
        path = Path(sys.argv[1]) / f'{name}-{seat}-{version}.json'
        session.load_save(json.loads(path.read_bytes()), session.revision)
        for turn in range(1, turns+1):
            if seat == 'observer':
                session.command('observe_turn', {}, session.revision)
            else:
                session.command('end_turn', {}, session.revision)
                session.command('ai', {'turn': turn}, session.revision)
                if session.game.state.phase == 'arrivals':
                    session.command('arrivals', {}, session.revision)
            state = session.game.state
            assert state.turn == turn+1 and state.phase == 'city'
            save = session.export_save()
            print(json.dumps(dict(scenario=name, seat=seat, version=version, turn=turn,
                                  engine=march_core.backend_status()['engine'],
                                  view=fingerprint(session.view()), save=fingerprint(save),
                                  checksum=save['checksum'], rng=state.rng.state, draws=state.rng.draws)))
