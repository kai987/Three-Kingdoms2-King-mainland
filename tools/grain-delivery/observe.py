"""Run from repository root. No state or elapsed time shared between arms."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from remake import industry
from remake.session import CampaignSession

plan = json.loads(Path('docs/verification/grain-delivery/plan.json').read_text())
rules = json.loads(Path(plan['rules']).read_text())
options = json.loads(Path(plan['options']).read_text())['options']


def run(pair):
    opening, arm = pair
    result = dict(opening=opening, arm=arm, samples=[])
    try:
        session = CampaignSession([Path(f'game/data/campaigns/{opening}.json')], record_journal=False)
        args = dict(rules | options, seed=plan['seed'], faction='observer', taxation=5, fiscal_balance=4)
        if arm:
            args[plan['field']] = arm
        session.command('new', args, 0)
        for _ in range(plan['turns']):
            session.command('observe_turn', {}, session.revision)
            state = session.game.state
            orders = industry.pool(state)['orders']
            result['samples'].append(dict(turn=state.turn, phase=state.phase, orders=len(orders),
                                          grain=sum(c.grain for c in state.cities.values()),
                                          held=sum(bool(o['wait']) for o in orders)))
        data = session.export_save(compact=True)
        session.load_save(data, session.revision)
        result.update(reload=data == session.export_save(compact=True),
                      sha256=sha256(json.dumps(data, sort_keys=True).encode()).hexdigest())
    except Exception as error:
        result['stop'] = repr(error)
    return result


if __name__ == '__main__':
    pairs = [(o, a) for o in plan['observer'] for a in plan['arms']]
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(run, pairs))
    for row in rows:
        print(json.dumps(row, sort_keys=True))
    if not all(row.get('reload') and len(row['samples']) == plan['turns'] for row in rows):
        raise SystemExit(1)
