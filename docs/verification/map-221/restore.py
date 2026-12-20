"""Load both save formats, compare all old rows, then repeat a compact round trip."""
import json
from pathlib import Path
import sys
from remake.campaign import Catalog, Campaign, verified_save_content

files = sorted(Path(sys.argv[1]).glob('*.json'))
assert len(files) == 58
moving = sorted((Path(sys.argv[1]) / 'moving').glob('*.json'))
assert len(moving) == 2
files.extend(moving)
for file in files:
    name = file.name.split('.')[0]
    game = Campaign(Catalog(Path('game/data/campaigns')/(name+'.json')))
    save = json.loads(file.read_text())
    before = verified_save_content(save)['state']
    game.load_save(save, game.revision)
    after = game.to_dict()
    for records in [after['cities'], after['extension']['grain_market'],
                    *(after['extension'][key]['cities'] for key in
                      ('civil_staff', 'domestic', 'logistics', 'treasury', 'facilities', 'city_development'))]:
        for key in ('shangjun', 'dingxiang'):
            del records[key]
    assert after == before, (name, [key for key in before if before[key] != after.get(key)])
    current = game.export_save(compact=True)
    game.load_save(current, game.revision)
    assert current == game.export_save(compact=True)
    if file in moving:
        assert len(game.state.extension['travel']['marches']) == 1
    print(file.relative_to(sys.argv[1]), 'OK', len(game.state.cities))
