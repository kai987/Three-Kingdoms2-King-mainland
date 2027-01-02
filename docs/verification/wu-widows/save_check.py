"""Prepare previous-catalog saves, then verify that new opening posts never move existing officers."""
import json
from pathlib import Path
import sys

from remake.session import CampaignSession

OUT = Path('build/ladies-late')


def check(chapter, create):
    session = CampaignSession([Path('game/data/campaigns') / (chapter + '.json')], record_journal=False)
    path = OUT / (chapter + '-previous.json')
    if create:
        session.command('new', dict(faction='wu', seed=2026, households=True, opening_marriages=1,
                                    officer_bonds=True, full_world=True, historical_women=True), 0)
        path.write_text(json.dumps(session.export_save(compact=True)))
        return
    saved = json.loads(path.read_text())
    session.load_save(saved, 0)
    state = session.game.state
    session.game.validate(state)
    assert session.export_save(compact=True) == saved
    for key in ([410] if chapter == '238-01' else [410, 583]):
        assert state.extension['free_locations'][str(key)] == 'lujiang'
        assert state.officers[key].faction_id is None
    print(chapter, 'old save roundtrip OK')


if __name__ == '__main__':
    if sys.argv[1:] not in (['before'], ['after']):
        raise SystemExit('Pass before or after')
    OUT.mkdir(parents=True, exist_ok=True)
    for scenario in ('211-07-tongguan', '217-07', '238-01'):
        check(scenario, sys.argv[1] == 'before')
