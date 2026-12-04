"""For each published campaign, generate an observer save/reload/advance experiment."""
import json
from copy import deepcopy
from pathlib import Path
from random import Random
from remake.campaign import Campaign,Catalog,digest

def run(path, seed):
    rng = Random(seed)
    catalog = Catalog(path)
    first = Campaign(catalog, record_journal=False)
    first.command('new', dict(faction='observer', seed=seed), 0)
    turns = rng.randrange(1, 4)
    for _ in range(turns):
        first.command('observe_turn', {}, first.revision)
    expected = first.export_save()
    orders = [False, True]
    rng.shuffle(orders)
    clones = []
    for compact in orders:
        saved = first.export_save(compact=compact)
        copy = Campaign(catalog, record_journal=False)
        copy.load_save(deepcopy(saved), 0)
        assert copy.export_save() == expected, (path, seed, compact, 'load')
        clones.append(copy)
    first.view()
    assert first.export_save() == expected, (path, seed, 'read')
    for game in [first, *clones]:
        game.command('observe_turn', {}, game.revision)
    final = first.export_save()
    for copy in clones:
        assert copy.export_save() == final, (path, seed, 'next turn')
    return dict(scenario=catalog.data['id'],seed=seed,warmup_turns=turns,
                before=expected['checksum'],after=final['checksum'])
data=Path('game/data')
catalogs=json.loads((data/'campaigns/index.json').read_text())['catalogs']
for i, name in enumerate(catalogs):
    print(json.dumps(run(data/name,410301+i)),flush=True)
