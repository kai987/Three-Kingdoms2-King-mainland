"""Exercise historical debut, household visibility and service isolation in each opening."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'source'))
from remake import campaign, households, payroll


def inspect(path, plan, world=False):
    if world:
        from remake.session import CampaignSession
        session = CampaignSession([path], record_journal=False)
        catalog = session.surveyed_catalog(session.world_catalog(session.game.catalog))
    else:
        catalog = campaign.Catalog(path)
    game = campaign.Campaign(catalog)
    data = catalog.data
    homes = data['initial_owners']
    owner = next(r['id'] for r in data['factions'] if r['id'] != 'neutral' and r['id'] in homes.values())
    game.command('new', dict(faction=owner, seed=plan['seed'], households=True, officer_bonds=True), 0)
    s = game.state
    waiting = s.extension['women_debut']
    expected = {str(k) for k, p in catalog.women.items()
                if plan['women_debut'] <= s.year - p.birth_year < plan['service']}
    assert set(waiting) == expected, (path, waiting, expected)
    actual = {i for c in s.cities.values() for i in c.roster.officer_ids}
    assert len(actual) == sum(len(c.roster.officer_ids) for c in s.cities.values())
    assigned = {i.runtime_id for c in s.cities.values() for i in payroll._paid_roster(s, c)}
    members = {p['key'] for p in households._candidates(game, s, ai_owners=set(homes.values())-{'neutral'})}
    for key, person in catalog.women.items():
        age = s.year - person.birth_year
        if age < plan['women_debut']:
            assert key not in s.officers
        if str(key) in expected:
            o = s.officers[key]
            assert not o.troops and o.faction_id is None and key not in actual and key not in assigned
            assert str(key) not in s.extension['free_locations']
            if s.cities[waiting[str(key)]['city']].owner != 'neutral':
                assert key in members, (path, key)
    stocks, armies = catalog.opening_garrisons
    assert s.soldiers['initial'] == sum(armies.values()) + sum(x['reserves'] for x in stocks.values())
    before = game.export_save(compact=True)
    game._spawn_eligible(s)
    assert before == game.export_save(compact=True)
    game.load_save(before, game.revision)
    assert before == game.export_save(compact=True)
    return dict(scenario=path.stem, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                faction=owner, women=len(catalog.women), waiting=waiting,
                soldiers=s.soldiers['initial'], early_posts=len(actual & set(map(int, expected))))


if __name__ == '__main__':
    settings = json.loads((ROOT/'docs/verification/women-debut/plan.json').read_text())
    paths = sorted(p for p in (ROOT/'game/data/campaigns').glob('*.json') if p.name != 'index.json')
    assert len(paths) == settings['scenarios']
    extended = sys.argv[1:] == ['--extended']
    if extended:
        supplement = ROOT/'game/data/supplements/279-11.json'
        print(json.dumps(inspect(supplement, settings), sort_keys=True), flush=True)
        paths.append(supplement)
    for source in paths:
        row = inspect(source, settings, extended)
        if extended:
            row['world'] = True
        print(json.dumps(row, sort_keys=True), flush=True)
