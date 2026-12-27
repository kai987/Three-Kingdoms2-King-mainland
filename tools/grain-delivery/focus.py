"""Additional fixed calendar pairs. All changes of ownership remain in the sample."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch
from observe import options, rules, plan, CampaignSession, industry
from remake import merchandise

config = json.loads(Path('docs/verification/grain-delivery/focus.json').read_text())


def run(case):
    opening, seed, arm = case
    result = dict(opening=opening, seed=seed, arm=arm, samples=[])
    starts, ends, friendly = set(), set(), set()
    send, finish = merchandise.dispatch, merchandise.finish
    returned = 0

    def dispatch(state, pool, bid, *args, **kwargs):
        send(state, pool, bid, *args, **kwargs)
        key = pool['orders'][-1]['id']
        assert key not in starts
        starts.add(key)
        if kwargs.get('diplomatic_batch') is not None:
            friendly.add(key)

    def settle(state, pool, order, **kwargs):
        nonlocal returned
        key = order['id']
        assert key in starts and key not in ends
        finish(state, pool, order, **kwargs)
        ends.add(key)
        returned += int(order['returning'])

    try:
        ss = CampaignSession([Path(f'game/data/campaigns/{opening}.json')], record_journal=False)
        args = dict(rules | options, seed=seed, faction='observer', taxation=5, fiscal_balance=4)
        if arm:
            args[plan['field']] = arm
        ss.command('new', args, 0)
        game = ss.game
        small = {k for k, n in Counter(c.owner for c in game.state.cities.values()).items()
                 if k != 'neutral' and n <= 2}
        result['initial_small'] = len(small)
        # As in tax-long, omit only the presentation response.
        game.view = lambda: {}
        with patch.object(merchandise,'dispatch',dispatch), patch.object(merchandise,'finish',settle):
            for _ in range(config['turns']):
                old = game.state.turn
                game.command('observe_turn', {}, game.revision)
                state = game.state
                assert state.turn == old + 1
                owned = {k:c for k,c in state.cities.items() if c.owner != 'neutral'}
                owners = {c.owner for c in owned.values()}
                orders = industry.pool(state)['orders']
                assert starts - ends == {o['id'] for o in orders} and len(orders)==len(starts)-len(ends)
                hungry = sum(bool(state.extension['food']['cities'][k]['meal'].get('missing')) for k in owned)
                unpaid = sum(w['owner'] in owners for w in state.extension.get('payroll',{}).get('shortfalls',{}).values())
                sample = [len(owned), sum(c.grain for c in owned.values()), hungry, unpaid, len(owners & small),
                          len(orders), sum(bool(o['wait']) for o in orders), len(starts), len(friendly),
                          len(ends)-returned, returned]
                assert len(sample) == len(config['metrics'])
                result['samples'].append([[state.turn,state.year,state.month,state.day],sample])
        del game.view
        saved = ss.export_save(compact=True)
        ss.load_save(saved, ss.revision)
        result.update(reload=saved == ss.export_save(compact=True),
                      sha256=sha256(json.dumps(saved,sort_keys=True).encode()).hexdigest())
    except Exception as error:
        result['stop'] = repr(error)
    return result


if __name__ == '__main__':
    pairs = [(o, seed, arm) for o, seed in config['cases'] for arm in config['arms']]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for row in pool.map(run, pairs):
            print(json.dumps(row,sort_keys=True,separators=(',',':')),flush=True)
