"""Observe why a city missing a meal can or cannot receive a new order.

Runs in a separate process. No rights, cash, shipments or seed are edited.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from run import D, PLAN
from remake import (agriculture, cattle_routes, city_revenue, fiscal, grain_caravans,
                    grain_delivery, grain_market, merchandise, session, winter_supply)


def observe(game, state, pool, batch, key):
    city = state.cities[key]
    meals = state.extension['food']['cities']
    gap = meals[key]['meal'].get('missing')
    if not gap or city.owner=='neutral':
        return None
    market = grain_market.row(state,key)
    accounts = state.extension['taxation']['cities']
    with agriculture.reading_duty(game, state):
        fronts = winter_supply.threatened(state)
        ledger = grain_delivery.snapshot(game, state, pool)
        net = merchandise.graph(game, state, city.owner, 'grain')
        paths = cattle_routes.search(game, state, key, net)
        legal = []
        for k, ways in paths.items():
            src = state.cities[k]
            if src.owner=='neutral' or (src.owner!=city.owner and
                                        not cattle_routes.terms(state, city.owner, src.owner, net)):
                continue
            lots = grain_caravans.offer(state,src,pool['towns'][k],meals[k]['meal'],
                                         accounts[k],fronts,ledger,pool,batch)
            days = min(cattle_routes.cost(w, 1, cattle_routes.privileged(state,w[0]))[0] for w in ways)
            legal.append(dict(city=k,days=days,owner=src.owner,raw_surplus_lots=max(0,lots)))
        return dict(turn=state.turn, key=key, owner=city.owner, missing=gap, stock=city.grain,
                    market=market['stock'], gold=city.gold, floor=fiscal.floors(state, city)[0],
                    power=city_revenue.purchasing_power(state,key), incoming=ledger(city)['incoming'],
                    accessible=sorted(legal, key=lambda r:(r['days'],r['city'])))


def run(case, seed, keys):
    session.configure_game_process()
    args = json.loads(Path(PLAN['options']).read_text())[1]
    folder = 'supplements' if case=='279-11' else 'campaigns'
    ss = session.CampaignSession([Path('game/data')/folder/(case+'.json')], record_journal=False)
    ss.command('new', dict(args, faction='observer', seed=seed, difficulty='normal',
                           lifespan='historical', civilian_market=2), 0)
    game = ss.game
    game.view = lambda: {}
    base = grain_caravans.match
    rows = []

    def traced(game, state, pool, batch):
        observations = [r for k in keys if (r:=observe(game,state,pool,batch,k))]
        start = pool['next']
        used = base(game,state,pool,batch)
        for r in observations:
            r['dispatched'] = [o['id'] for o in pool['orders'] if o['id']>=start and o['target']==r['key']]
            rows.append(r)
        return used

    grain_caravans.match = traced
    try:
        for _ in range(PLAN['turns']):
            game.command('observe_turn', {}, game.revision)
    finally:
        grain_caravans.match = base
        del game.view
    digest = sha256(json.dumps(ss.export_save(compact=True),sort_keys=True).encode()).hexdigest()
    import gzip
    with gzip.open(D/'candidate'/f'{case}_{seed}.json.gz') as f:
        assert json.load(f)['save']==digest
    return dict(case=case, seed=seed, save=digest, rows=rows)


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1],int(sys.argv[2]),sys.argv[3:]),indent=2))
