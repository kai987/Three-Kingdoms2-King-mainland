"""Capture only the two identities under test from actual opening rosters."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from remake.session import CampaignSession

DOC = Path('docs/verification/kin54')
PLAN = json.loads((DOC / 'plan.json').read_text())
IDS = {'san14-candidate-0147', 'san14-candidate-0157'}


def capture(task):
    filename, full, rules = task
    session = CampaignSession([Path('game/data') / filename], record_journal=False)
    session.command('new', dict(rules, faction='observer', seed=PLAN['seed'],
                                difficulty='normal', lifespan='historical'), 0)
    return dict(file=filename, full=bool(full), roster={
        str(slot): p.person_id for slot, p in session.game.state.officers.items()
        if p.person_id in IDS
    })


if __name__ == '__main__':
    options = json.loads((DOC / 'options.json').read_text())
    tasks = [(f, full, rules) for index in ('campaigns', 'supplements')
             for f in json.loads(Path(f'game/data/{index}/index.json').read_text())['catalogs']
             for full, rules in enumerate(options)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for row in pool.map(capture, tasks):
            print(json.dumps(row, separators=(',', ':')), flush=True)
