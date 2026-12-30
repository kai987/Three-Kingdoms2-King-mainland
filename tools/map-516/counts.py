"""Count actual rule entries separately from timing on the same nine turns."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'build/m516'


def replay():
    sys.path[:0] = [str(Path.cwd() / 'source'), str(ROOT / 'docs/verification/map-225')]
    from check import CampaignSession, RULES, SEED
    from remake import domestic, facilities, staging_supply, treasures
    totals = Counter()

    def count(module, name):
        key = module.__name__.split('.')[-1] + '.' + name
        previous = getattr(module, name)

        def tracked(*args, **kw):
            totals[key] += 1
            return previous(*args, **kw)

        setattr(module, name, tracked)

    for module, name in [(domestic, '_appoint'), (facilities, '_new_city'),
                         (treasures, '_governor'), (staging_supply, 'route_key')]:
        count(module, name)
    for scenario, full in [('208-10', False), ('190-01', True), ('235-01', True)]:
        session = CampaignSession([Path('game/data/campaigns') / (scenario + '.json')], record_journal=False)
        session.command('new', dict(**RULES, full_world=full, faction='observer', seed=SEED), 0)
        session.load_save(json.loads((BUILD / (scenario + '.json')).read_bytes()), session.revision)
        for i in range(3):
            totals.clear()
            session.command('observe_turn', {}, session.revision)
            session.export_save(compact=True)
            print(json.dumps(dict(scenario=scenario, turn=i + 1, version=sys.argv[1], calls=totals)))


if __name__ == '__main__':
    if len(sys.argv) > 1:
        replay()
    else:
        env = dict(os.environ, PYTHONHASHSEED='0', MARCH_CORE_BACKEND='python', PYTHONPATH='')
        with (ROOT / 'docs/verification/map-516/counts.jsonl').open('wb') as log:
            for version, cwd in [('base', BUILD / 'base'), ('new', ROOT)]:
                subprocess.run([sys.executable, '-B', __file__, version], cwd=cwd, env=env, check=True, stdout=log)
