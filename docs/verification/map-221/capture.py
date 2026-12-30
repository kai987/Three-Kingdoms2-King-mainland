"""Two real concurrent player orders. Advance via the repository's normal soak driver."""
from pathlib import Path
import json
import sys
sys.path.insert(0, 'tools/campaign-soak')
from run import Replay, assert_invariants
from remake.campaign import Catalog

replay = Replay(Catalog(Path('game/data/campaigns/194-06.json')), 'yuan_shao', 221, 'python')
game = replay.game
targets = {'dingxiang': ('yanmen', 183), 'shangjun': ('xihe', 104)}
for target, (source, officer) in targets.items():
    assert game.state.cities[target].owner == 'neutral'
    replay.command('depart', source=source, target=target, officers=[officer], route_mode='land')
    assert len(game.state.extension['travel']['marches']) == list(targets).index(target)+1
assert_invariants(game)


def check_save():
    save = game.export_save(compact=True)
    game.load_save(save, game.revision)
    assert game.export_save(compact=True) == save


check_save()
for _ in range(7):
    replay.command('end_turn')
    replay.resolve()
    assert_invariants(game)
    owners = {key: game.state.cities[key].owner for key in targets}
    print(json.dumps(dict(turn=game.state.turn, owners=owners, commands=replay.commands)), flush=True)
    if set(owners.values()) == {'yuan_shao'}:
        break
assert set(owners.values()) == {'yuan_shao'}
for target, (_, officer) in targets.items():
    assert officer in game.state.cities[target].roster.officer_ids
check_save()
print('in transit and post-capture compact saves OK')
