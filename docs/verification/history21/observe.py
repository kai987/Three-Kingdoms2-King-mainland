"""Carry a real November 279 save through the March decision window."""
from collections import Counter
from pathlib import Path
import json
from remake.session import CampaignSession
from remake.history_arc import decisions, kind

path = Path('game/data/supplements/279-11.json')
session = CampaignSession([path], record_journal=False)
session.command('new', dict(faction='observer', seed=2026, full_world=True), 0)
for turn in range(1, 17):
    state = session.game.state
    assert state.turn == turn and state.phase == 'city', (turn, state.phase)
    choices = decisions(state)
    if turn > 1:
        assert choices[kind('fleet')] == choices[kind('jiahq')] == 'record'
    print(turn, state.year, state.month, state.day, state.cities['danyang'].owner,
          Counter(c.owner for c in state.cities.values())['wu'], sorted(choices), flush=True)
    if turn == 16:
        break
    session.command('observe_turn', {}, session.revision)
    save = json.loads(json.dumps(session.export_save(compact=True)))
    cold = CampaignSession([path], record_journal=False)
    cold.load_save(save, 0)
    assert cold.export_save(compact=True) == save
    session = cold
