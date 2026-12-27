"""PYTHONPATH=source python3 -B docs/verification/families/openings.py"""
from pathlib import Path
from hashlib import sha256
import json
from remake import households, civil_staff
from remake.session import CampaignSession
from remake.military_map import snapshot

rules = json.loads(Path('docs/verification/map-567/rules.json').read_text())
print('opening\towner\tofficers\tfemale_rate\tcandidates\tnew_female\teligible\tinput_sha256',flush=True)
for source in sorted(Path('game/data').glob('*/[0-9]*.json')):
    data = json.loads(source.read_text())
    owner = next(k for k in ['shu','wu','wei',*data['initial_owners'].values()]
                 if k != 'neutral' and k in data['initial_owners'].values())
    session = CampaignSession([source],record_journal=False)
    session.command('new',dict(rules,faction=owner,seed=2026,full_world=True,households=True),0)
    game = session.game
    state = game.state
    book = snapshot(game,state,session.revision)['council']['families']
    actors = [r['candidate'] for r in state.extension['civil_staff']['cities'].values() if r['candidate']]
    assert all(x['portrait'] in civil_staff.PORTRAITS for x in actors)
    saved = session.export_save(compact=True)
    session.load_save(saved,session.revision)
    assert households.view(session.game,session.game.state)==book
    print(source.stem,owner,len(state.officers),book['rate'],len(actors),sum(x['gender']=='female' for x in actors),
          len(book['candidates']),sha256(source.read_bytes()).hexdigest(),sep='\t',flush=True)
