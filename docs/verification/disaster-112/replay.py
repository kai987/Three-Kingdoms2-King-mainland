"""Record controlled opening clocks. Run with base then candidate PYTHONPATH."""
import json
from pathlib import Path

from remake import civil_staff, historical_disasters
from remake.session import CampaignSession

for scenario, seed, seat, version, length in (
        ('190-01', 24670, 'ma_teng', 7, 4),
        ('194-06', 151514, 'observer', 11, 7),
        ('208-10', 2, 'wei', 0, 10),
        ('208-10', 2, 'wei', 12, 10)):
    session = CampaignSession([Path('game/data/campaigns') / (scenario+'.json')], record_journal=False)
    session.command('new', dict(faction=seat, seed=seed, disaster_rules_version=version), 0)
    game = session.game
    state = game.state
    for turn in range(1, length+1):
        if turn > 1:
            game._complete_turn(state)
            game._spawn_eligible(state)
            game._reconcile_factions(state)
            civil_staff.synchronize(game, state, monthly=state.day == 1)
        game.validate(state)
        assert state.turn == turn
        episodes = [historical_disasters.details(x) for x in historical_disasters.ledger(state) or []]
        print(json.dumps(dict(scenario=scenario, version=version, seed=seed, seat=seat, turn=turn,
                              checksum=session.export_save()['checksum'], episodes=episodes), sort_keys=True))
