"""Measure existing full-world openings. No changes to campaign stocks."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys


def load(path):
    return json.loads(Path(path).read_text())


ref = load('docs/verification/trade34/plan.json')
base = load('docs/verification/population-balance/plan.json')
cfg = load(ref['config'])
cases = Path(cfg['scenarioList']).read_text().splitlines()
options = (load(base['rules']) | load(base['options'])['options'] | base['override'] | cfg['override'] |
           ref['override'] | ref['change'] | dict(operational_rules=24, adaptive_payroll=True))


def opening(name, seed):
    from remake.session import CampaignSession
    from remake import military_budget, city_economy, public_granary, grain_units
    src = Path('game/data')/('supplements' if name=='279-11' else 'campaigns')/(name+'.json')
    session = CampaignSession([src], record_journal=False)
    session.command('new', dict(options, seed=seed), 0)
    g = session.game
    s = g.state
    cities = {}
    with grain_units.using(s):
        absent = city_economy.absent_troops(g,s)
        seats = public_granary.headquarters(g,s)
        for k,c in s.cities.items():
            if c.owner == 'neutral':
                continue
            active = military_budget.active_garrison(s,c,absent)
            bill = military_budget.fixed_expenses(g,s,c,active)
            cities[k] = dict(owner=c.owner, name=g.catalog.map_cities[k]['name'],
                             grain=c.grain, gold=c.gold, capacity=public_granary.capacity(g,s,c,seats),
                             population=s.extension['city_development']['cities'][k]['population'], **bill)
    print(name,len(cities),flush=True)
    return cities


if __name__ == '__main__':
    assert len(cases) == len(set(cases)) == 30
    seed = int(sys.argv[2])
    with ProcessPoolExecutor(4) as pool:
        data = dict(zip(cases,pool.map(opening, cases, [seed]*len(cases))))
    Path(sys.argv[1]).write_text(json.dumps(dict(options=dict(options, seed=seed), cases=data),ensure_ascii=False,sort_keys=True)+'\n')
