"""Produce a scratch spectator save using the same options as the setup screen."""
import json
from pathlib import Path
from remake.session import CampaignSession

session = CampaignSession([Path('game/data/campaigns/200-01.json')], record_journal=False)
options = json.loads(Path('build/realm47/options.json').read_text())[1]
assert 'opening_reserves' not in options
session.command('new', dict(options, faction='observer', seed=2026), 0)
Path('build/kin53/spectator.tk2.json').write_text(json.dumps(session.export_save(compact=True)))
