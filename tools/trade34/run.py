"""Run the frozen full-world panel, including real observer combat and save/reload."""
import gzip
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import runpy
import subprocess
import sys
import time

PLAN = json.loads(Path('docs/verification/trade34/plan.json').read_text())
OLD = json.loads(Path(PLAN['config']).read_text())
CASES = Path(OLD['scenarioList']).read_text().splitlines()
assert len(set(CASES)) == len(CASES) == PLAN['cases']
assert OLD['seeds'] == PLAN['seeds'] and OLD['turns'] == PLAN['turns']


def one(out, arm, case, seed):
    from remake import facilities, city_economy
    p = runpy.run_path('tools/perf31/run.py')
    p['configure'](PLAN['arm'])
    e = p['engine']
    e.PLAN['override'].update(PLAN['override'])
    if arm == 'budget':
        e.PLAN['override'].update(PLAN['change'])
    record = e.sample
    from remake import payroll
    pay = payroll.pay_city
    deficits = {}

    def observe(state, city, previous, shortfalls):
        cash, stock = city.gold, city.grain
        receipts = pay(state, city, previous, shortfalls)
        unpaid = sum(r["gold_paid"] < r["gold"] or r["grain_paid"] < r["grain"] for r in receipts.values())
        if unpaid:
            acc = state.extension["taxation"]["cities"][city.id]
            money, grain, gap, missing = (sum(r[k] for r in receipts.values())
                                         for k in ("gold", "grain", "gold_paid", "grain_paid"))
            deficits[city.id] = [city.owner, unpaid, money-gap, grain-missing, cash, stock, money, grain,
                                 acc["stipend"].get("gold", 0), acc["settlement"]["covered"],
                                 state.extension["civic_affairs"]["loans"].get(city.id, 0), len(receipts)]
        return receipts

    payroll.pay_city = observe
    prev = time.process_time_ns()

    def sample(game, bill):
        nonlocal prev
        now = time.process_time_ns()
        row = record(game, bill)
        row["deficits"] = deficits.copy()
        deficits.clear()
        s = game.state
        row['cpu'] = now-prev
        if s.day == 1:
            rates = [facilities.market_rate(game, city_economy.town_level(game, s, k), 'buy',
                     s.month, state=s, city=k) for k,c in s.cities.items() if c.owner != 'neutral']
            row['prices'] = [sum(rates),len(rates),max(rates,default=0)]
            from remake import grain_rotation
            row['age'] = grain_rotation.census(s)
        prev = time.process_time_ns()
        return row

    e.sample = sample
    return e.run(str(Path(out)/arm),case,seed,PLAN['stage'])


if __name__ == '__main__':
    if sys.argv[1]=='one':
        sys.exit(one(*sys.argv[2:5], int(sys.argv[5])))
    folder, arm, workers = sys.argv[1:]
    assert arm in ('base','budget')

    def launch(job):
        case, seed = job
        target = Path(folder)/arm/str(seed)/str(PLAN['stage'])/(case+'.json.gz')
        if target.exists():
            with gzip.open(target) as f:
                old = json.load(f)
            if old['status']=='complete':
                return 0
            raise RuntimeError(f'Keep incomplete run separately before retrying {target}')
        return subprocess.call([sys.executable,'-B',__file__,'one',folder,arm,case,str(seed)])

    with ThreadPoolExecutor(int(workers)) as pool:
        sys.exit(int(any(list(pool.map(launch,[(c,s) for c in CASES for s in PLAN['seeds']])))))
