"""Replay prior stress cases. Attribute shortfalls to actual stores and paid receipts."""
from pathlib import Path
import gzip, json, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,'tools/population-balance')
import run
from remake import payroll,grain_market
ROOT = Path('docs/verification/winter-supply')
PLAN = json.loads((ROOT/'plan.json').read_text())

def probe(job):
    case, seed = job
    run.PLAN['override']['realm_support']=True
    pay, sample = payroll.pay_city, run.sample
    events=[]
    def capture(s,c,what,gap):
        r=s.extension['taxation']['cities'][c.id]['flow']
        m=grain_market.row(s,c.id)
        events.append([s.turn,c.id,what,gap,c.grain,c.gold,m['stock'],m['monthly_supply'],r['due'],len(c.roster.officer_ids)])
    def paid(state,city,*args):
        rows=pay(state,city,*args)
        for k in ('gold','grain'):
            gap=sum(r[k]-r[k+'_paid'] for r in rows.values())
            if gap:
                capture(state,city,k,gap)
        return rows
    def record(game,billed):
        s=game.state
        if s.month in (12,1,2):
            for k,c in s.cities.items():
                n=s.extension['food']['cities'][k]['meal'].get('missing',0)
                if c.owner!='neutral' and n:
                    capture(s,c,'missing',n)
        return sample(game,billed)
    payroll.pay_city,run.sample=paid,record
    dst=Path('build/s27/probe')
    assert not run.run(dst,case,seed,23)
    f=Path(str(seed))/'23'/(case+'.json.gz')
    ref=json.load(gzip.open(Path(PLAN['reuse'])/f))
    for row in ref['rows']:
        del row['support']
    assert ref==json.load(gzip.open(dst/f))
    out=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'probe'
    out.mkdir(exist_ok=True)
    (out/f'{case}-{seed}.json.gz').write_bytes(gzip.compress(json.dumps(events).encode(),mtime=0))

if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=6,max_tasks_per_child=1) as pool:
        list(pool.map(probe,PLAN['pilot']))
