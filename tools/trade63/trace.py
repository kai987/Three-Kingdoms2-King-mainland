"""Optional call trace for missing meals. Run with the selected arm on PYTHONPATH."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from remake import city_revenue, fiscal, grain_flow, grain_market, industry, payroll, session
from run import PLAN

cover_meal = grain_flow.cover


def observe(game, state, city, missing, civilian):
    paid = cover_meal(game, state, city, missing, civilian)
    if paid < missing:
        stock = grain_market.row(state, city.id)
        flow = state.extension['taxation']['cities'][city.id]['flow']
        print(state.turn, city.id, missing-paid, stock['stock'], stock['monthly_supply'],
              city.gold, flow['due'], fiscal.floors(state, city)[0],
              payroll.monthly_due(state, city)['gold'], city_revenue.purchasing_power(state, city.id),
              industry.pool(state)['towns'][city.id]['stock'], flush=True)
    return paid


def inventories(state):
    rows = {}
    for city in state.cities.values():
        if city.owner == 'neutral':
            continue
        row = state.extension['food']['cities'][city.id]
        m = row['meal']
        if m.get('missing') or city.grain < 3*m.get('need', 0):
            rows[city.id] = dict(owner=city.owner, gold=city.gold, grain=city.grain, meal=m,
                                 stock=industry.pool(state)['towns'][city.id]['stock'].copy(),
                                 lots=sum(q['n'] for q in row['lots']), herd=row['herd'], protected=row['protected'])
    return rows


if __name__ == '__main__':
    session.configure_game_process()
    args = json.loads(Path(PLAN['options']).read_text())[1]
    case, seed = sys.argv[1:3]
    folder = 'supplements' if case == '279-11' else 'campaigns'
    ss = session.CampaignSession([Path('game/data')/folder/(case+'.json')], record_journal=False)
    ss.command('new', dict(args, faction='observer', difficulty='normal', seed=int(seed),
                           lifespan='historical', civilian_market=1), 0)
    game = ss.game
    game.view = lambda: {}
    history = []
    with patch.object(grain_flow, 'cover', observe):
        for _ in range(PLAN['turns']):
            game.command('observe_turn', {}, game.revision)
            history.append(inventories(game.state))
    Path(f'{case}_{seed}_detail.json').write_text(json.dumps(history))
