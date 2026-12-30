"""Reproduce the June 210 dual-shock transition from a fresh game, without private saves."""
from pathlib import Path
import json

from remake.session import CampaignSession

session = CampaignSession([Path('game/data/campaigns/208-10.json')], record_journal=False)
session.command('new', dict(faction='observer', seed=2026, full_world=True,
                            disaster_rules_version=19), 0)
for turn in range(1, 67):
    if turn > 1:
        session.command('observe_turn', {}, session.revision)
    state = session.game.state
    assert state.turn == turn
    if turn < 61:
        continue
    rows = state.extension['events']['items']
    shocks = [(r['details']['event'], r['details']['origin']['lat'])
              for r in rows if r['kind'] == 'earthquake' and r['turn'] == turn]
    if turn == 62:
        assert (state.year, state.month, state.day) == (210, 6, 11)
        assert sorted(shocks) == [('belt-210-fenwei', 3931), ('belt-210-sunda', -765)]
    saved = session.export_save(compact=True)
    session.load_save(saved, session.revision)
    assert session.export_save(compact=True) == saved
    print(json.dumps(dict(turn=turn, date=[state.year, state.month, state.day],
                          shocks=shocks, draws=state.rng.draws, checksum=saved['checksum']),
                     separators=(',', ':')), flush=True)
