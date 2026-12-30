"""Five-year, paired observer campaign. Capture discarded-view-independent raw receipts."""
import gzip
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

BASE = Path('build/relief43')
PLAN = json.loads(Path('docs/verification/relief43/plan.json').read_text())
CASES = Path(PLAN['scenarios']).read_text().splitlines()
ORDER = PLAN['priority']+[c for c in CASES if c not in PLAN['priority']]
assert len(set(ORDER)) == len(ORDER) == 30


def one(arm,case,seed):
    from remake import payroll, facilities, city_economy, grain_rotation, strategic_ai
    from time import process_time_ns as cpu
    p = runpy.run_path('tools/perf31/run.py')
    p['configure']('adaptive')
    e = p['engine']
    opts = json.loads((BASE/'options.json').read_text())[1]
    opts.update(faction='observer',difficulty='normal',lifespan='historical')
    opts.update(json.loads(os.environ.get('RELIEF_OPTIONS','{}')))
    e.PLAN['override'].update(opts)
    e.PLAN['turns'] = PLAN['turns']
    original = e.sample
    pay = payroll.pay_city
    deficits,ai = {},0
    def observe(state,city,previous,shortfalls):
        cash, stock = city.gold, city.grain
        receipts = pay(state,city,previous,shortfalls)
        unpaid = sum(r['gold_paid']<r['gold'] or r['grain_paid']<r['grain'] for r in receipts.values())
        if unpaid:
            acc = state.extension['taxation']['cities'][city.id]
            money, grain, given, paid = (sum(r[k] for r in receipts.values())
                                         for k in ('gold','grain','gold_paid','grain_paid'))
            deficits[city.id] = [city.owner,unpaid,money-given,grain-paid,cash,stock,money,grain,
                                 acc['stipend'].get('gold',0), acc['settlement']['covered'],
                                 state.extension['civic_affairs']['loans'].get(city.id,0),len(receipts)]
        return receipts
    payroll.pay_city=observe
    started = cpu()
    def sample(game,bill):
        nonlocal started,ai
        elapsed=cpu()-started
        row=original(game,bill)
        s=game.state
        row.update(cpu=elapsed,ai=ai,deficits=deficits.copy(),hungry={
            k:[c.owner,c.gold,c.grain,s.extension['food']['cities'][k]['meal']['missing']]
            for k,c in s.cities.items() if c.owner!='neutral' and s.extension['food']['cities'][k]['meal'].get('missing')})
        deficits.clear()
        ai=0
        if s.day==1:
            rates=[facilities.market_rate(game,city_economy.town_level(game,s,k),'buy',
                     s.month,state=s,city=k) for k,c in s.cities.items() if c.owner!='neutral']
            row['prices']=[sum(rates),len(rates),max(rates,default=0)]
            row['age']=grain_rotation.census(s)
        if case=='209-06' and seed==18402 and s.turn-1 in (99,153):
            target=BASE/arm/f'turn{s.turn-1}.json.gz'
            target.write_bytes(gzip.compress(json.dumps(game.to_dict(),separators=(',',':')).encode(),mtime=0))
        started=cpu()
        return row
    e.sample=sample
    from remake.campaign import Campaign
    original_ai=Campaign._ai
    def timed(*args,**kw):
        nonlocal ai
        begin=cpu()
        try:
            return original_ai(*args,**kw)
        finally:
            ai+=cpu()-begin
    Campaign._ai=timed
    return e.run(str(BASE/arm),case,seed,24)


if __name__=='__main__':
    if sys.argv[1]=='one':
        sys.exit(one(sys.argv[2],sys.argv[3],int(sys.argv[4])))
    arm,workers=sys.argv[1:3]
    jobs=[(c,s) for c in (sys.argv[3:] or ORDER) for s in PLAN['seeds']]
    def job(pair):
        case,seed=pair
        target=BASE/arm/str(seed)/'24'/(case+'.json.gz')
        if target.exists():
            with gzip.open(target) as f:
                d=json.load(f)
            assert d['status']=='complete' and len(d['rows'])==181
            return 0
        return subprocess.call([sys.executable,'-B',__file__,'one',arm,case,str(seed)])
    with ThreadPoolExecutor(int(workers)) as pool:
        sys.exit(int(any(list(pool.map(job,jobs)))))
