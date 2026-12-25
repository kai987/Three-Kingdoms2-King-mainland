"""Prepare two isolated 5.43 contact saves using current scenario armies."""
from pathlib import Path
import json

from browser_soldier_fixture import _positions, _contact, _save
from remake import battle_grid
from remake.campaign import Campaign, Catalog


def contact(catalog, mode):
    game = Campaign(catalog)
    game.command('new', dict(faction='wei', seed=2026, battle_rules_version=536), game.revision)
    city = game.state.cities['jiujiang']
    ids = sorted(city.roster.officer_ids, key=lambda i: (-game.state.officers[i].profile.martial_strength, i))[:10]
    actor = ids[0]
    game.command('allocate', dict(city=city.id, officer=actor, troops=1000), game.revision)
    state = game.state
    game._start_expanded_battle(state, state.cities[city.id], state.cities['danyang'], ids, manual_deployment=False)
    state.phase = 'battle'
    battle = state.battle
    target = battle['defenders'][0]['id']
    if mode == 'field':
        _contact(game, actor, target)
    else:
        x, y = battle_grid._field(battle)['camp']
        _positions(game, {actor: (x-1, y), target: (x, y)})
    game.command('attack', dict(battle_id=battle['id'], actor=actor, target=target), game.revision)
    row = game.state.battle['extended']['siege']
    assert row['mode'] == mode and row['stage'] == 'formation'
    return _save(game)['save']


if __name__ == '__main__':
    dest = Path('build/m543')
    dest.mkdir(parents=True, exist_ok=True)
    catalog = Catalog(Path('game/data/campaigns/208-10.json'))
    for mode in ('field', 'siege'):
        data = contact(catalog, mode)
        (dest / f'{mode}.json').write_text(json.dumps(data), encoding='utf-8')
        print(mode, 'round-trip OK')
