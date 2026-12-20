"""Run with PYTHONPATH pointed at the base checkout to write genuine pre-change saves."""
import json
from pathlib import Path
import sys
from remake.campaign import Campaign, Catalog
from remake import observer

dest = Path(sys.argv[2])
dest.mkdir(exist_ok=True, parents=True)
for i, path in enumerate(sorted(Path(sys.argv[1]).glob('[0-9]*.json'))):
    game = Campaign(Catalog(path))
    game.state = game._new(observer.SEAT if i % 2 else next(iter(game.catalog.factions)), 221)
    game.validate(game.state)
    for compact in (True, False):
        save = game.export_save(compact=compact)
        (dest/f'{path.stem}.{save["version"]}.json').write_text(json.dumps(save, ensure_ascii=False))
assert len(list(dest.glob('*.json'))) == 58
# Also save with an existing order heading from Xihe to Shangdang.
moving = dest / 'moving'
moving.mkdir(exist_ok=True)
game = Campaign(Catalog(Path(sys.argv[1]) / '194-06.json'))
game.command('new', dict(faction='yuan_shao', seed=221, difficulty='normal'), game.revision)
game.command('depart', dict(source='xihe', target='shangdang', officers=[104], route_mode='land'), game.revision)
assert len(game.state.extension['travel']['marches']) == 1
for compact in (True, False):
    save = game.export_save(compact=compact)
    (moving/f'194-06.{save["version"]}.json').write_text(json.dumps(save, ensure_ascii=False))
print('58 openings, 2 with a march in progress')
