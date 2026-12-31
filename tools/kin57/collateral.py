"""Identify every officer whose limit differs from kin56, paired in the same state."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import importlib.util
import json
from pathlib import Path
from subprocess import check_output

from remake import households
from remake.session import CampaignSession

plan = json.loads(Path('docs/verification/kin57/plan.json').read_text())


@lru_cache(maxsize=1)
def baseline():
    spec = importlib.util.spec_from_file_location('remake.kin56', 'build/kin57/kin56.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compare(item):
    path, full, rules = item
    session = CampaignSession([path], record_journal=False)
    session.command('new', dict(rules, faction='observer', seed=plan['seed'],
                                difficulty='normal', lifespan='historical'), 0)
    game = session.game
    state = game.state
    candidates = list(households._candidates(game, state, ai_owners=set(state.extension['leaders'])))
    old = baseline()
    previous = old.allowances(game, state)
    changes = []
    for row in candidates:
        if row['female']:
            continue
        key = row['key']
        before = old.capacity(state, key, previous)
        if before != row['limit']:
            assert key in state.officers and type(key) is int
            changes.append((game.catalog.name(key), before, row['limit']))
    return path.stem, full, sorted(changes)


if __name__ == '__main__':
    target = Path('build/kin57/kin56.py')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(check_output(['git', 'show', plan['baseline'] + ':source/remake/consort_limits.py']))
    options = json.loads(Path('docs/verification/kin54/options.json').read_text())
    tasks = [(Path('game/data') / f, full, rules) for index in ('campaigns', 'supplements')
             for f in json.loads(Path(f'game/data/{index}/index.json').read_text())['catalogs']
             for full, rules in enumerate(options)]
    assert len(tasks) == 60
    counts = Counter()
    with ProcessPoolExecutor(max_workers=4) as pool:
        for scenario, full, changes in pool.map(compare, tasks):
            print(json.dumps([scenario, full, changes], ensure_ascii=False))
            counts.update(changes)
    for change, n in sorted(counts.items()):
        print(*change, n)
