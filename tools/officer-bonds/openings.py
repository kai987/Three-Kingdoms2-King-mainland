"""Check the diplomatic marriage projection for each installed scenario."""
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'source'))
from remake import campaign, households, succession


def inspect(path, seed):
    game = campaign.Campaign(campaign.Catalog(path))
    data = game.catalog.data
    faction = next(r['id'] for r in data['factions']
                   if r['id'] != 'neutral' and r['id'] in data['initial_owners'].values())
    game.command('new', dict(faction=faction, seed=seed, households=True, officer_bonds=True), 0)
    before = game.export_save(compact=True)
    with patch.object(succession, 'family_index', wraps=succession.family_index) as scan:
        view = households.view(game, game.state)
    assert scan.call_count == 1 and before == game.export_save(compact=True), path
    terms = view['negotiation']
    own, foreign = [], []
    for p in view['candidates']:
        if p['owner'] != faction:
            assert p.get('dynasty') and p['owner'] in terms['realms'], p
        if not p.get('dynasty'):
            continue
        assert p['age'] >= (13 if p['female'] else 15), p
        if p['wife'] or p['used']:
            assert p['ruler'] and not p['female'] and (not p['wife'] or p['used'] < p['limit']), p
        assert p['city'] in terms['cities'], p
        serving = p['key'] in game.state.cities[p['city']].roster.officer_ids
        assert serving != bool(p.get('uncommissioned')), p
        if not serving:
            assert str(p['key']) in game.state.extension['women_debut'], p
        (own if p['owner'] == faction else foreign).append(p)
    # Record the zero-pair cases too. These are not an assertion of affordability.
    pairs = sum(households._compatible(a, b) and
                (not a['ruler'] or not b['ruler'] or terms['realms'][b['owner']]['alliance'] is not None)
                for a in own for b in foreign)
    return dict(scenario=path.stem, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                faction=faction, domestic=len(own), foreign=len(foreign), compatible=pairs)


if __name__ == '__main__':
    plan = json.loads((ROOT / 'docs/verification/marriage-affinity/plan.json').read_text())
    for path in sorted((ROOT / 'game/data/campaigns').glob('*.json')):
        if path.name != 'index.json':
            print(json.dumps(inspect(path, plan['seed']), sort_keys=True), flush=True)
