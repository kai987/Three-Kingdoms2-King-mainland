"""Build old saves in an isolated import path, migrate and reload with current code."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PLAN = json.loads((ROOT/'docs/verification/women-debut/plan.json').read_text())
SCENARIOS = ('190-01', '200-01', '207-09', '208-10', '225-07')


def check(old):
    from remake.campaign import Catalog, Campaign
    for date in SCENARIOS:
        faction = 'dong_zhuo' if date == '190-01' else 'wei'
        game = Campaign(Catalog(ROOT/f'game/data/campaigns/{date}.json'))
        path = old/f'{date}.json'
        if len(sys.argv) > 1:
            game.command('new', dict(seed=PLAN['seed'], faction=faction), 0)
            assert 'women_debut' not in game.state.extension
            path.write_text(json.dumps(game.export_save(compact=True), sort_keys=True))
            (old/f'{date}.soldiers').write_text(json.dumps(game.state.soldiers))
            continue
        raw = json.loads(path.read_text())
        game.load_save(raw, 0)
        state = game.state
        game.validate(state)
        waiting = state.extension['women_debut']
        assert all(i not in c.roster.officer_ids for i in map(int, waiting) for c in state.cities.values())
        assert state.soldiers == json.loads((old/f'{date}.soldiers').read_text())
        saved = game.export_save(compact=True)
        game.load_save(saved, game.revision)
        assert game.export_save(compact=True) == saved
        print(json.dumps(dict(scenario=date, faction=faction, waiting=waiting,
                              before=hashlib.sha256(path.read_bytes()).hexdigest()), sort_keys=True))


if __name__ == '__main__':
    if len(sys.argv) > 1:
        check(Path(sys.argv[1]))
    else:
        sys.path.insert(0, str(ROOT/'source'))
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            archive = subprocess.check_output(['git', 'archive', PLAN['base'], 'source'], cwd=ROOT)
            subprocess.run(['tar', '-xf', '-', '-C', work], input=archive, check=True)
            for name in ('game', 'tools', 'research'):
                (folder/name).symlink_to(ROOT/name, target_is_directory=True)
            subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), work], cwd=ROOT,
                           env=dict(os.environ, PYTHONPATH=str(folder/'source')), check=True)
            check(folder)
