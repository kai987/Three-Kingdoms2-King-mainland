"""One public crop credit per month, three fresh deliveries and one shared meal per turn."""
from . import (operations, city_economy, food_regions as regions, industry,
               mining, workforce)
from .industry import require, natural

FIELD = 'food'
SALTS = (*mining.SALTS, 'salt')
METHODS = {'dry': (60,3), 'brine': (80,9)}
KINDS = ('meat','fish')
HEAD = 10


def enable(game,state,stage):
    require(natural(stage,1,3) and state.extension.get('farmland') and
            (industry.pool(state) or {}).get('stage') == 8, '三類食物需分區農牧、商隊和礦鹽業。')
    state.extension[FIELD] = dict(stage=stage, cities={}, orders=[], history=[], next=1,
                                  moved=state.turn-1, last=state.turn-1, month=state.year*12+state.month, ai=0)
    synchronize(game,state)


def normal(game,state,key):
    raw = city_economy._normal_income(game,key,state,(state.year,state.month),None)
    ordinary = raw.get('_farm',(raw['grain'],))[0]
    return city_economy._credit_harvest(raw,100,None), ordinary


def synchronize(game,state):
    pool = state.extension[FIELD]
    towns = pool['cities']
    geo = regions.geography(game)
    for key,c in state.cities.items():
        if key in towns:
            if towns[key]['owner'] != c.owner:
                towns[key].update(owner=c.owner,method='none')
            continue
        # Freeze normal household, stream and coastal capacity once at activation.
        # Future improvements to wheat yields never multiply the fishery.
        _,base = normal(game,state,key)
        rest = base - regions.share(game,state,key,base)
        rights = [rest*p//100 for p in geo[key][:3]]
        breeding = max(2,base//150) if pool['stage']>=2 and base else 0
        towns[key] = dict(owner=c.owner, rights=rights, method='none', level=0,
                          herd=breeding, protected=breeding, deaths=0, pending=[0,0], lots=[],
                          harvest={}, meal={}, salt=0, waste=0, field=0, births=0, killed=0)


def staffing(row, sailors):
    """Request household work only after soldiers and industry. One shift per person."""
    domestic,river,sea = row['rights']
    requested = (40 + row['level']*20) if river+sea else 0
    return dict(fishers=max(0,requested-sailors),
                herders=20 if domestic or row['protected'] else 0,
                curers=10 if row['method']!='none' else 0)


def budget(game,state,key,adjusted,rates,labor):
    """Subtract the original animal/fish component before applying its own shocks."""
    pool = state.extension[FIELD]
    row = pool['cities'][key]
    total,ordinary = normal(game,state,key)
    stock = regions.share(game,state,key,ordinary)
    rest = max(0,ordinary-stock)
    caps = row['rights']
    # Capacity cannot turn a failed harvest into free supply. Normalize only if
    # the undamaged local base has fallen below the fixed non-field allocation.
    other = [v*rest//max(1,sum(caps),rest) for v in caps]
    regular = [total-stock-sum(other),stock,*other]
    available = regular[1:]
    if pool['stage']>=3:
        jobs = labor.get('jobs',{'fishers':40+row['level']*20,'herders':20})
        hands = jobs.get('herders',0)
        if row['protected'] or caps[0]:
            available[:2] = [v*hands//20 for v in available[:2]]
        # Upgrading the landing creates new work. Unstaffed boats add nothing.
        fishers = jobs.get('fishers',0)
        for i in (2,3):
            available[i] = available[i]*fishers//40
    grain = min(regular[0],adjusted*regular[0]//max(1,total))
    impacts = list(rates.get(key,(0,)*4))
    outbreak = regions.outbreak(state,key,row)
    if outbreak:
        for i,n in enumerate(regions.HAZARDS['herd'][outbreak-1]):
            impacts[i] = min(100,impacts[i]+n)
    losses = [n*percent//100 for n,percent in zip(available,impacts)]
    outputs = [grain]+[n-cost for n,cost in zip(available,losses)]
    return dict(normal=regular,output=outputs,outbreak=outbreak,loss=[regular[0]-grain,*losses],
                poultry=regions.geography(game)[key][3])


def start_month(game,state):
    pool = state.extension[FIELD]
    stamp = state.year*12+state.month
    if pool['month']>=stamp:
        raise ValueError('Food production already committed')
    synchronize(game,state)
    for key,r in pool['cities'].items():
        if state.cities[key].owner=='neutral':
            r.update(pending=[0,0],meal={},harvest={})
    pool['month'] = stamp
    p = industry.pool(state)
    if pool['stage']>=3 and state.cities.keys()!=p['towns'].keys():
        # Dated foundings occur after industry.tick but before the first
        # harvest. Register the new districts before locking their labor.
        from .strategy import KEY
        industry.synchronize(state,state.extension[KEY])
    return regions.hazards(state), workforce.index(state,p) if pool['stage']>=3 else None


def herd_change(r,report,weather):
    protected = r['protected']
    if not protected:
        return 0,0
    excess = r['herd']-protected
    illness = report['outbreak']
    mortality = max(weather,regions.HAZARDS['herd'][illness-1][0] if illness else 0)
    died = (excess*mortality+99)//100
    room = max(0,protected*3-r['herd']+died)
    births = min(room,protected,sum(report['output'][1:3])//(HEAD*5)) if not illness else 0
    return died,births


def credit(game,state,city,income,batch):
    pool = state.extension[FIELD]
    r = pool['cities'][city.id]
    rates,index = batch
    labor = workforce.allocate(state,industry.pool(state),city.id,index) if index else None
    report = budget(game,state,city.id,income['grain'],rates,labor)
    grain,stock,house,river,sea = report['output']
    # A limited share of milk/meat production can remain on the hoof. Breeders
    # never become rations. No horses, draft oxen or animals lost to disease.
    died,births = herd_change(r,report,rates.get(city.id,(0,0))[0])
    r['herd'] += births-died
    r['deaths'] += died
    r['births'] += births
    report['retained'] = HEAD*births
    r.update(harvest=report,pending=[stock+house-HEAD*births,river+sea])
    # All existing warehouses, contracts and grain bonuses see only cereals.
    if labor and labor['jobs'].get('weavers'):
        return dict(income,grain=grain,weavers=labor['jobs']['weavers'])
    return dict(income,grain=grain)


def add(row,kind,n,method,expires):
    if n:
        row['lots'].append(dict(kind=kind,n=n,method=method,expires=expires))


def take(row,n,accept):
    """Earliest usable expiry first. Return exact slices for onward shipment."""
    result = []
    for q in sorted(row['lots'],key=lambda lot:lot['expires']):
        if n and accept(q):
            amount = min(n,q['n'])
            result.append(dict(q,n=amount))
            q['n'] -= amount
            n -= amount
    row['lots'] = [q for q in row['lots'] if q['n']]
    return result


def expire(row,now):
    row['waste'] += sum(q['n'] for q in take(row,10**12,lambda q:q['expires']<=now))


def process(row,town,now,staff):
    mode = row['method']
    if mode=='none' or not staff:
        return
    percent,life = METHODS[mode]
    salt = sum(industry.stock(town,k) for k in SALTS)
    room = min(200,salt*100) if mode=='brine' else 200
    used = 0
    fresh = [sum(q['n'] for q in row['lots'] if q['method']=='fresh' and q['kind']==k) for k in KINDS]
    total = sum(fresh)
    room = min(room,total)
    fish = (room*fresh[1]+total//2)//max(1,total)
    for kind,n in zip(KINDS,(room-fish,fish)):
        eligible = lambda q:q['kind']==kind and q['method']=='fresh'
        made = n*percent//100
        if made:
            take(row,n,eligible)
            add(row,kind,made,mode,now+life)
            row['waste'] += n-made
            used += n
    if mode=='brine':
        due = (used+99)//100
        row['salt'] += due
        for key in SALTS:
            n = min(due,industry.stock(town,key))
            if n:
                industry.consume(town,key,n)
                due -= n


def begin_meals(game,state):
    pool = state.extension[FIELD]
    if pool['last']>=state.turn:
        raise ValueError('Food payment already committed')
    pool['last'] = state.turn
    if state.extension.get('fiscal_balance') in (3, 4):
        for account in state.extension['taxation']['cities'].values():
            account['flow'].update(private=0,procured=0,cost=0,borrowed=0)
    for r in pool['cities'].values():
        expire(r,state.turn+1)
    return workforce.index(state,industry.pool(state)) if pool['stage']>=3 else None


def serve(state,city,required,part,batch):
    pool = state.extension[FIELD]
    row = pool['cities'][city.id]
    now = state.turn+1
    food = industry.pool(state)
    town = food['towns'][city.id]
    # The monthly boundary is installment 3, then 1 and 2.
    fresh = [city_economy.turn_rations(q,part) for q in row['pending']]
    if part==2:
        row['pending'] = [0,0]
    for kind,n in zip(KINDS,fresh):
        add(row,kind,n,'fresh',now+1)
    if pool['stage']>=3 and operations.allowed(state,city,'food'):
        row['method'] = ('brine' if any(industry.stock(town,k) for k in SALTS) else 'dry')
    # Dilute the customary cereal share in grazing country. Never process
    # food the residents need before the next harvest.
    fresh = [sum(q['n'] for q in row['lots'] if q['method']=='fresh' and q['kind']==k) for k in KINDS]
    total = sum(fresh)
    normal_output = row['harvest'].get('normal',[0]*5)
    percent = 15+85*normal_output[1]//max(1,sum(normal_output))
    quota = required*percent//100
    later = {3:(1,2),1:(2,),2:()}[part]
    reserve = sum(required-min(quota,sum(city_economy.turn_rations(n,i) for n in row['pending'])) for i in later)
    target = min(total,required,max(quota,required+reserve-city.grain))
    if row['method']=='none':
        target = min(total,required)
    fish = (fresh[1]*target+total//2)//total if total else 0
    used = dict(meat=target-fish,fish=fish)
    for kind in KINDS:
        take(row,used[kind],lambda q:q['method']=='fresh' and q['kind']==kind)
    due = required-target
    for q in take(row,max(0,due-city.grain),lambda q:q['method']!='fresh'):
        used[q['kind']] += q['n']
        due -= q['n']
    if pool['stage']>=2 and due>city.grain:
        slaughter = min(row['herd']-row['protected'], (due-city.grain+HEAD-1)//HEAD)
        row['herd'] -= slaughter
        row['killed'] += slaughter
        eaten = min(slaughter*HEAD,due-city.grain)
        used['meat'] += eaten
        due -= eaten
        add(row,'meat',slaughter*HEAD-eaten,'fresh',now+1)
    if pool['stage']>=2:
        staffed = not batch or workforce.allocate(state,food,city.id,batch)['jobs'].get('curers',0)==10
        process(row,town,now,staffed)
    paid = min(city.grain,due)
    row['meal'] = dict(need=required,grain=paid,missing=due-paid,**used)
    return due


def report(game,state,income,labor):
    rates = regions.hazards(state)
    out = {}
    pool = state.extension[FIELD]
    other_jobs = None
    for key,row in pool['cities'].items():
        c = state.cities[key]
        from . import han_autonomy
        if not han_autonomy.inhabited(state,key):
            continue
        hands = labor.get(key)
        if pool['stage']>=3 and hands is None:
            # Player views do not include foreign labor registers. Forecast
            # their actual production without adding those registers to the view.
            if other_jobs is None:
                other_jobs = workforce.index(state,industry.pool(state))
            hands = workforce.allocate(state,industry.pool(state),key,other_jobs)
        info = budget(game,state,key,income[key]['grain'],rates,hands)
        grain,stock,house,river,sea = info['output']
        _,births = herd_change(row,info,rates.get(key,(0,0))[0])
        info.update(grain=grain,meat=stock+house,fish=river+sea,retained=births*HEAD,
                    held=[sum(q['n'] for q in row['lots'] if q['kind']==k) for k in KINDS],
                    salt=sum(industry.stock(industry.pool(state)['towns'][key],k) for k in SALTS))
        if hands and hands['jobs'].get('weavers'):
            info['weavers'] = hands['jobs']['weavers']
        out[key] = info
    return out


def field_meal(state,key,limit):
    row = state.extension[FIELD]['cities'][key]
    floor = max(0,row['meal'].get('need',0)-state.cities[key].grain)
    eligible = lambda q:q['method']!='fresh' and q['expires']>state.turn
    stock = sum(q['n'] for q in row['lots'] if eligible(q))
    n = min(limit,max(0,stock-floor))
    if n:
        take(row,n,eligible)
        row['field'] += n
    return n


def validate(game,state):
    from . import food_trade as trade
    pool = state.extension[FIELD]

    def check(ok):
        if not ok:
            raise ValueError('Invalid food ledger')

    def amounts(seq,n):
        return isinstance(seq,list) and len(seq)==n and all(natural(v) for v in seq)

    def lot(q):
        check(isinstance(q,dict) and set(q)=={'kind','method','n','expires'}
              and q['kind'] in KINDS and natural(q['n'],1) and q['method'] in ('fresh','dry','brine')
              and natural(q['expires'],state.turn+1,state.turn+{'fresh':2,'dry':3,'brine':9}[q['method']]))

    check(isinstance(pool,dict) and set(pool)==set('cities orders history next moved last month ai stage'.split())
          and natural(pool['stage'],1,3) and state.extension.get('farmland')
          and industry.pool(state)['stage']==8 and pool['cities'].keys()==state.cities.keys()
          and pool['moved']==pool['last']==state.turn-1 and pool['month']==state.year*12+state.month
          and natural(pool['ai'],0,state.turn) and natural(pool['next'],1))
    for key,r in pool['cities'].items():
        check(set(r)==set('owner rights method level herd protected deaths pending lots harvest meal salt waste field births killed'.split())
              and r['owner']==state.cities[key].owner and amounts(r['rights'],3) and amounts(r['pending'],2)
              and all(natural(r[k]) for k in ('herd','protected','deaths','salt','waste','field','births','killed'))
              and r['herd']>=r['protected'] and natural(r['level'],0,2 if pool['stage']==3 else 0)
              and r['method'] in ('none','dry','brine')
              and (pool['stage']>=2 or r['method']=='none') and isinstance(r['lots'],list))
        for q in r['lots']:
            lot(q)
        m = r['meal']
        check(isinstance(m,dict) and (not m or (set(m)=={'need','missing','grain','meat','fish'}
              and all(natural(n) for n in m.values()) and m['need']*2==sum(m.values()))))
        h = r['harvest']
        check(isinstance(h,dict) and (not h or (set(h)=={'normal','output','loss','retained','poultry','outbreak'} and natural(h['outbreak'],0,3)
              and all(amounts(h[k],5) for k in ('normal','output','loss'))
              and natural(h['retained'],0,sum(h['output'][1:3])) and h['poultry']==regions.geography(game)[key][3])))
    check(isinstance(pool['orders'],list) and isinstance(pool['history'],list) and len(pool['history'])<=32)
    ids = set()
    for o in pool['orders']+pool['history']:
        check(isinstance(o,dict) and pool['stage']>=2 and natural(o['id'],1,pool['next']-1) and o['id'] not in ids
              and o['source'] in state.cities and o['target'] in state.cities and o['source']!=o['target']
              and o['good'] in trade.GOODS and natural(o['amount'],1,3))
        ids.add(o['id'])
    for o in pool['history']:
        check(set(o)=={'id','source','target','good','amount','turn','result'}
              and natural(o['turn'],1,state.turn) and o['result'] in ('delivered','expired','captured','blocked'))
    for o in pool['orders']:
        check(set(o)==set('id buyer seller source target node good amount lots cash fee started legs elapsed step wait'.split())
              and o['buyer'] in game.catalog.factions and o['seller'] in game.catalog.factions
              and natural(o['started'],1,state.turn) and natural(o['fee']) and natural(o['cash'])
              and o['cash'] in ({0} if o['buyer']==o['seller'] else
                  {((trade.PRICE[o['good']]*rate+50)//100)*o['amount'] for rate in
                   ((60,80,100,120,150,180,200,220) if 'market' in industry.pool(state) else (100,))})
              and natural(o['step'],0,len(o['legs'])-1) and natural(o['wait'],0,2)
              and o['legs'][-1]['city']==o['target'] and isinstance(o['lots'],list))
        for q in o['lots']:
            lot(q)
            check(q['kind']==trade.GOODS[o['good']] and q['method']!='fresh')
        check(sum(q['n'] for q in o['lots'])==(0 if o['good']=='livestock' else trade.SIZE*o['amount']))
        prev = 0
        for leg in o['legs']:
            check(leg['city'] in state.cities and leg['mode'] in ('land','river','sea')
                  and isinstance(leg['route'],str) and natural(leg['until'],prev))
            prev = leg['until']
        i = o['step']
        check(o['node']==(o['legs'][i-1]['city'] if i else o['source'])
              and natural(o['elapsed'],o['legs'][i-1]['until'] if i else 0,o['legs'][i]['until']))
