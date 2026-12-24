"""Run from the repository root with PYTHONPATH=source and -B."""
import ast
import json
import subprocess
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from remake import command_books
from remake.campaign import Catalog, Campaign, digest
from remake.march_core import using_backend

BASE = '3ed72ec55479a4a34c1e2b0b9a2e9eb3a227475a'
source = subprocess.check_output(['git', 'show', BASE + ':source/remake/command_books.py'], text=True)
fn = next(f for f in ast.parse(source).body if getattr(f, 'name', '') == 'initialize')
namespace = dict(vars(command_books))
exec(ast.get_source_segment(source, fn), namespace)
arms = {'control': namespace['initialize'], 'candidate': command_books.initialize}
catalog = Catalog(Path('game/data/campaigns/208-10.json'))

class Counted(dict):
    scans = 0

    def values(self):
        self.scans += 1
        return super().values()

def run(arm, opening):
    game = Campaign(catalog, record_journal=False)
    game.load_save(opening, 0)
    game.state.cities = Counted(game.state.cities)
    arms[arm](game, game.state)
    scans = game.state.cities.scans
    game.state.cities = dict(game.state.cities)
    ticks = []
    with patch.object(command_books, 'initialize', arms[arm]):
        for _ in range(3):
            start = perf_counter()
            view = game.command('observe_turn', {}, game.revision)
            save = game.export_save()
            ticks.append(dict(ms=round((perf_counter()-start)*1000, 3), turn=game.state.turn,
                              view=digest(view), save=save['checksum'], rng=save['state']['rng']))
    return dict(scans=scans, ticks=ticks)

with using_backend('python'):
    game = Campaign(catalog, record_journal=False)
    game.command('new', dict(seed=2026, faction='observer'), 0)
    opening = game.export_save()
    for i in range(3):
        row = {a: run(a, opening) for a in (list(arms) if i != 1 else reversed(arms))}
        print(json.dumps(row, sort_keys=True), flush=True)
        assert row['candidate']['scans'] == 1
        for a, b in zip(row['control']['ticks'], row['candidate']['ticks'], strict=True):
            assert dict(a, ms=None) == dict(b, ms=None)
