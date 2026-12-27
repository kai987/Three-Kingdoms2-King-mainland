"""Process-local counters around real commands. Never synthesize a game turn."""
from collections import Counter
from functools import wraps
import json


def install(run, path, arm, seed, key):
    from remake import command_books, diplomacy, fiscal, mining, payroll, tax_service, taxation
    spend = command_books.spend
    counts = Counter()
    rows = []
    plan = tax_service.plan
    order = taxation.order
    project = tax_service.order
    operate = mining.operate
    surrender = diplomacy._accept_surrender
    pay = payroll.pay_city
    sample = run.sample
    planning = False

    @wraps(plan)
    def policy(game,state):
        nonlocal planning
        planning = True
        try:
            return plan(game,state)
        finally:
            planning = False

    @wraps(spend)
    def charged(state,city,kind,**opts):
        before = command_books.unspent(state,city.owner) if planning else None
        result = spend(state,city,kind,**opts)
        if planning:
            counts['policyBooks'] += before-command_books.unspent(state,city.owner)
        return result

    @wraps(order)
    def levy(game,state,city,data,**opts):
        if not planning:
            return order(game,state,city,data,**opts)
        before = command_books.unspent(state,city.owner)
        result = order(game,state,city,data,**opts)
        kind = 'routine' if opts.get('routine') else 'paidLevy'
        counts[kind] += 1
        counts[kind+'Books'] += before-command_books.unspent(state,city.owner)
        return result

    @wraps(project)
    def civic(game,state,city,row,data,**opts):
        start = data['action']=='repair_district'
        if start:
            ok = fiscal.funded(state,city,dict(workers=data['workers'],turns=3,gold=0,grain=0),mine=False)
        result = project(game,state,city,row,data,**opts)
        if start:
            counts['repair'] += 1
            counts['unfunded'] += int(not ok)
        return result

    @wraps(operate)
    def site(state,p,city,k,op,batch=None):
        if op=='develop_site':
            ok = fiscal.funded(state,city,mining.project(k,p['mining'][k]['level']))
        result = operate(state,p,city,k,op,batch)
        if op=='develop_site':
            counts['mines'] += 1
            counts['unfunded'] += int(not ok)
        return result

    @wraps(surrender)
    def concede(game,state,owner,target,other):
        result = surrender(game,state,owner,target,other)
        counts['surrenders'] += 1
        return result

    @wraps(pay)
    def payroll_city(*args,**kwargs):
        state,city = args[:2]
        before = (city.gold,city.grain)
        result = pay(*args,**kwargs)
        credit = state.extension['taxation']['cities'][city.id]['stipend']
        if credit:
            counts['inKind'] += credit['gold']
            counts['inKindGrain'] += credit['grain']
        bill = state.extension['taxation']['cities'][city.id].get('settlement', {})
        if bill:
            counts['covered'] += bill['covered']
            counts['paid'] += bill['paid']
            counts['issued'] += bill['issued']
            if bill['issued']:
                counts['rotatingCities'] += 1
            if arm=='final' and city.owner=='shu' and state.turn>36:
                counts['shuCovered'] += bill['covered']
                counts['shuMissing'] += sum(r['gold']-r['gold_paid'] for r in result.values())
        assert before[0]-city.gold+credit.get('gold',0)+bill.get('covered',0)==sum(r['gold_paid'] for r in result.values())
        assert before[1]-city.grain-credit.get('grain',0)==sum(r['grain_paid'] for r in result.values())
        for receipt in result.values():
            for field in ('gold','grain'):
                counts[field+'Due'] += receipt[field]
                counts[field+'Missing'] += receipt[field]-receipt[field+'_paid']
        return result

    def record(state):
        assert counts['covered'] == counts['paid']
        rows.append(dict(counts))
        counts.clear()
        return sample(state)

    command_books.spend = charged
    tax_service.plan = policy
    taxation.order = levy
    tax_service.order = civic
    mining.operate = site
    diplomacy._accept_surrender = concede
    payroll.pay_city = payroll_city
    run.sample = record

    def finish():
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_text(json.dumps(dict(arm=arm,seed=seed,key=key,counts=rows),sort_keys=True)+'\n')
    return finish
