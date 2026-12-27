"""Fresh process for each 180-turn run. Record only actual successful transactions."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
import json,subprocess,sys

sys.path[:0] = ['tools/tax-long','tools/fiscal']
import run,report,audit

ROOT = Path('build/grain-flow/raw')
PLAN = json.loads(Path('docs/verification/grain-flow/plan.json').read_text())
ALL = [f'{s}/{k}' for k in report.KEYS for s in PLAN['seeds']]
ALL.sort(key=lambda n:n not in PLAN['focus'])
assert len(set(ALL))==len(ALL)==90 and PLAN['turns']==run.PLAN['turns']==180


def instrument(folder, key):
    from remake import grain_flow as flow,merchandise,industry,tax_service
    counts = Counter()
    rows,orders,deliveries = [],[],[]
    ids = set()
    sample = run.sample
    dispatch,finish,shift = merchandise.dispatch,merchandise.finish,tax_service.shift
    def book(state,p,bid,*args,**kwargs):
        delivery = kwargs.get('routine_batch') is not None
        result = dispatch(state,p,bid,*args,**kwargs)
        if delivery:
            r = p['orders'][-1]
            assert r['id'] not in ids
            ids.add(r['id'])
            orders.append([state.turn,r['id'],r['source'],r['target'],r['seller'],r['buyer'],
                           bid['amount']*flow.UNIT,bid['cash'],bid['fee']+5,bid['days']])
            counts['external' if r['seller']!=r['buyer'] else 'internal']+=1
        return result
    def receive(state,p,r):
        result = finish(state,p,r)
        if r['id'] in ids:
            ids.remove(r['id'])
            deliveries.append([state.turn,r['id'],int(r['returning']),r['cash']])
        return result
    def work(state,city,row,allocation):
        sites=industry.pool(state)['mining']
        for k in allocation['sites']:
            job=sites[k]
            if 'left' in job:
                assert flow.fiscal.valid_deposit(state,job,True,flow.fiscal.mining.project(k,job['level'])['workers'])
        result=shift(state,city,row,allocation)
        if row['shift']['short']:
            counts['missedWork']+=row['shift']['short']
        return result
    def record(state):
        frame = sample(state)
        city_counts = Counter(c.owner for c in state.cities.values())
        for k,account in state.extension['taxation']['cities'].items():
            row = account['flow']
            counts['balance']+=row['due']
            for field in ('private','procured','cost','borrowed'):
                counts[field]+=row[field]
            if state.day==1:
                for field in ('sold','earned','processed','repaid','sent','ordered','freight'):
                    counts[field]+=row[field]
                if city_counts[account['owner']]<=2:
                    counts['smallSold']+=row['sold']
                    counts['smallEarned']+=row['earned']
        rows.append(dict(counts))
        counts.clear()
        return frame
    run.sample=record
    merchandise.dispatch=book
    merchandise.finish=receive
    tax_service.shift=work
    def end():
        dst = folder/'flow'/(key+'.json')
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_text(json.dumps(dict(rows=rows,orders=orders,deliveries=deliveries,pending=sorted(ids)),
                                  sort_keys=True,separators=(',',':'))+'\n')
    return end


def one(arm,name):
    from remake import grain_flow
    seed,key=name.split('/')
    grain_flow.PHASE=PLAN['arms'].index(arm)+1
    run.PLAN['options'].update(seed=int(seed),fiscal_balance=3)
    run.OUT=ROOT/arm/seed
    dest = Path('game/data')/('supplements' if key=='279-11' else 'campaigns')/(key+'.json')
    end = audit.install(run,run.OUT/'audit'/(key+'.json'),arm,int(seed),key)
    flow = instrument(run.OUT,key)
    print('start',arm,name,flush=True)
    result=run.run(5,dest)
    end()
    flow()
    print('end',arm,name,result,flush=True)
    return result


if __name__=='__main__':
    if sys.argv[1]=='one':
        sys.exit(one(*sys.argv[2:]))
    arms = PLAN['arms'][:2] if sys.argv[1]=='steps' else ['final']
    jobs = [(a,n) for a in arms for n in (ALL if a=='final' else PLAN['focus'])]
    assert len(jobs)==len(set(jobs))
    with ThreadPoolExecutor(int(sys.argv[2])) as pool:
        codes = list(pool.map(lambda args:subprocess.call([sys.executable,__file__,'one',*args]),jobs))
    sys.exit(int(any(codes)))
