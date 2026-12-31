"""Perishable cargo uses the commercial road network and an absolute use-by turn."""
from . import operations, agriculture, cattle_routes as roads, command_books, food, industry, merchandise, workforce
from .industry import require, natural

GOODS = {'dried_meat':'meat','dried_fish':'fish','livestock':'live'}
SIZE = 50
PRICE = {'dried_meat':15,'dried_fish':12,'livestock':18}


def available(row,good,arrival):
    if good=='livestock':
        return (row['herd']-row['protected'])*food.HEAD
    return sum(q['n'] for q in row['lots'] if q['kind']==GOODS[good] and
               q['method']!='fresh' and q['expires']>arrival)


def rights(state,net,a,b):
    return a.owner==b.owner or bool(roads.terms(state,b.owner,a.owner,net))


def offers(game,state,key,good,count,direction,*,automatic=False):
    pool = state.extension.get(food.FIELD)
    require(pool and pool['stage']>=2 and good in GOODS and direction in ('buy','sell')
            and natural(count,1,3) and key in state.cities)
    home = state.cities[key]
    require(home.owner!='neutral' and (automatic or home.owner==state.player))
    bids = []
    sale = direction=='sell'
    p = industry.pool(state)
    labor = workforce.index(state,p)
    # One directed search per receiving city, reused for every matching source.
    available_hands = {}
    with agriculture.reading_duty(game,state):
        adjacent = None
        regional = 'market' in p
        if regional:
            from . import civilian_market as cm
            holds = {}
            for o in pool['orders']:
                if o['good'] == good:
                    holds[o['target']] = holds.get(o['target'], 0)+o['amount']
        if sale and not regional and 'grain_delivery' in state.extension:
            net = roads.network(game, state, home.owner)
            adjacent = {e.target for e in net.edges.values() if e.source == key}
        for dest,other in state.cities.items():
            if key==dest or other.owner=='neutral':
                continue
            if adjacent is not None and (other.owner == home.owner or dest not in adjacent):
                continue
            a,b = (home,other) if sale else (other,home)
            r = pool['cities'][a.id]
            if (not sale and (a.owner!=b.owner or automatic and operations.stage(state)>=24)
                    and not operations.allowed(state,a,'food')):
                continue
            n = SIZE*count
            if available(r,good,state.turn+1)<n:
                continue
            if (automatic or a.owner!=b.owner and not sale) and a.grain<r['meal'].get('need',0)*2:
                continue
            if sale and regional and a.owner==b.owner:
                continue
            if sale and not regional and a.owner!=b.owner and (b.gold<500 or b.grain>max(2500,3*pool['cities'][b.id]['meal'].get('need',0))):
                continue
            if a.id not in available_hands:
                available_hands[a.id] = workforce.free(state,p,a.id,labor)
            if available_hands[a.id]<workforce.shipment(count):
                continue
            mode = 'livestock' if good=='livestock' else 'dried'
            net = merchandise.graph(game,state,b.owner,mode)
            if not rights(state,net,a,b):
                continue
            unit = PRICE[good] if a.owner!=b.owner else 0
            if regional and unit:
                ctx = cm.climate(game,state,b)
                have = available(pool['cities'][b.id], good, state.turn+1)//SIZE + holds.get(b.id,0)
                if sale and have+count > cm.target(ctx, good):
                    continue
                if sale and a.grain < r['meal'].get('need',0)*2:
                    continue
                ceiling = cm.budget(state,b) if sale else b.gold
                rate = cm.factor(ctx,good,have,any(b.owner in pair for pair in net.conflicts))
                unit = cm.scaled(unit,rate)
            for path in merchandise.paths(game,state,b.owner,a.id,b.id,mode,count):
                leg = merchandise.consignment(path,good,count)
                arrival = state.turn+(leg['days']+9)//10
                if available(r,good,arrival)<n or b.gold<unit*count+leg['fee']:
                    continue
                if regional and unit and sale and (leg['days']>cm.MAX_DAYS or unit*count+leg['fee']>ceiling):
                    continue
                bids.append(dict(source=a.id,target=b.id,good=good,amount=count,unit=unit,
                                 cash=unit*count,fee=leg['fee'],days=leg['days'],cargo=[leg]))
    return sorted(bids,key=lambda b:(b['cash']+b['fee'],b['days'],b['source'],b['target']))


def dispatch(state,bid,home):
    pool = state.extension[food.FIELD]
    a,b = (state.cities[bid[k]] for k in ('source','target'))
    r = pool['cities'][a.id]
    leg = bid['cargo'][0]
    arrival = state.turn+(leg['days']+9)//10
    n = SIZE*bid['amount']
    good = bid['good']
    command_books.spend(state,home,'strategy')
    if good=='livestock':
        r['herd'] -= n//food.HEAD
        cargo = []
    else:
        cargo = food.take(r,n,lambda q:q['kind']==GOODS[good] and q['method']!='fresh' and q['expires']>arrival)
        require(sum(q['n'] for q in cargo)==n)
    b.gold -= bid['cash']+bid['fee']
    pool['orders'].append(dict(id=pool['next'],buyer=b.owner,seller=a.owner,source=a.id,target=b.id,
        node=a.id,good=good,amount=bid['amount'],lots=cargo,cash=bid['cash'],fee=bid['fee'],
        started=state.turn,legs=leg['legs'],elapsed=0,step=0,wait=0))
    pool['next'] += 1


def close(state,pool,o,result):
    a,b = (state.cities[o[k]] for k in ('source','target'))
    if result=='delivered':
        recipient = pool['cities'][b.id]
        if o['good']=='livestock':
            recipient['herd'] += o['amount']*SIZE//food.HEAD
        else:
            recipient['lots'].extend(o['lots'])
        if a.owner!=b.owner:
            from . import dynamic_diplomacy
            a.gold += o['cash']
            if 'city_revenue' in state.extension:
                from . import city_revenue
                city_revenue.delivered(state,o,o['cash'],o['fee'])
            dynamic_diplomacy.record_trade(state,b.owner,a.owner)
    else:
        # Escrow goes back to a surviving buyer's city. Spent freight is sunk.
        refund = b if b.owner==o['buyer'] else next((c for c in state.cities.values() if c.owner==o['buyer']),None)
        if refund:
            refund.gold += o['cash']
        pool['cities'][a.id]['waste'] += o['amount']*SIZE
    pool['history'].append(dict(id=o['id'],source=a.id,target=b.id,good=o['good'],amount=o['amount'],
                                turn=state.turn+1,result=result))
    del pool['history'][:-32]
    pool['orders'].remove(o)


def advance(game,state):
    pool = state.extension[food.FIELD]
    if pool['moved']>=state.turn:
        return
    pool['moved'] = state.turn
    with agriculture.reading_duty(game,state):
        for o in list(pool['orders']):
            if any(q['expires']<=state.turn+1 for q in o['lots']):
                close(state,pool,o,'expired')
                continue
            a,b = (state.cities[o[k]] for k in ('source','target'))
            if (a.owner,b.owner)!=(o['seller'],o['buyer']):
                close(state,pool,o,'captured')
                continue
            net = merchandise.graph(game,state,b.owner,'livestock' if o['good']=='livestock' else 'dried')
            left = 10
            while o['step']<len(o['legs']):
                leg = o['legs'][o['step']]
                edge = net.edges.get((o['node'],leg['route']))
                if (not rights(state,net,a,b) or not edge or edge.target!=leg['city'] or
                        edge.target!=b.id and state.cities[edge.target].owner not in net.transit):
                    o['wait'] += 1
                    if o['wait']>=3:
                        close(state,pool,o,'blocked')
                    break
                o['wait'] = 0
                used = min(left,leg['until']-o['elapsed'])
                left -= used
                o['elapsed'] += used
                if o['elapsed']<leg['until']:
                    break
                o['step'] += 1
                o['node'] = leg['city']
                if o['step']==len(o['legs']):
                    close(state,pool,o,'delivered')
                    break
                if not left:
                    break


def order(game,state,city,data):
    from .strategy import check_keys
    op = data['op']
    pool = state.extension.get(food.FIELD)
    require(pool and pool['stage']>=2)
    row = pool['cities'][city.id]
    if op=='food_method':
        check_keys(data,'op','method')
        require(data['method'] in ('none','dry','brine'))
        row['method'] = data['method']
    elif op=='food_landing':
        check_keys(data,'op')
        develop(state,city,row)
    elif op=='food_slaughter':
        check_keys(data,'op')
        require(row['herd']>row['protected'],'種畜不可出欄。')
        command_books.spend(state,city,'strategy')
        row['herd'] -= 1
        row['killed'] += 1
        food.add(row,'meat',food.HEAD,'fresh',state.turn+2)
    elif op=='food_trade':
        check_keys(data,'op','bid','direction')
        bid = data['bid']
        require(isinstance(bid,dict) and isinstance(bid.get('good'),str))
        bids = offers(game,state,city.id,bid['good'],bid.get('amount'),data['direction'])
        require(bid in bids,'商路、庫存或效期已變，請重新查價。')
        dispatch(state,bids[bids.index(bid)],city)
    else:
        require(False)


def develop(state,city,row):
    p = industry.pool(state)
    require(state.extension[food.FIELD]['stage']>=3 and row['level']<2 and sum(row['rights'][1:]))
    workforce.require(state,p,city.id,20)
    industry.pay(state,city,p['towns'][city.id],(1+row['level'])*120)
    row['level'] += 1


def manage(game,state):
    """One intervention per eligible realm per month. Prioritize near-term shortages."""
    pool = state.extension[food.FIELD]
    if state.day!=21 or pool['stage']<3 or pool['ai']==state.turn:
        return
    pool['ai'] = state.turn
    p = industry.pool(state)
    arrivals = {o['target'] for o in pool['orders']}
    candidates = {}
    for key,c in state.cities.items():
        if c.owner=='neutral' or not operations.allowed(state,c,'food'):
            continue
        row = pool['cities'][key]
        need = row['meal'].get('need',0)
        gap = 2*need-c.grain
        water = sum(row['rights'][1:])
        short = 3*need > sum(row['harvest'].get('output',()))-row['harvest'].get('retained',0)
        if (gap>0 and key not in arrivals) or (gap<=0 and short and water>=240 and row['level']<2 and c.gold>=1200):
            candidates.setdefault(c.owner,[]).append((gap,water,key))
    batch = workforce.index(state,p)
    for owner in sorted(candidates):
        choices = candidates[owner]
        if not command_books.can_spend(state,owner,'strategy'):
            continue
        gap,water,key = max(choices)
        city = state.cities[key]
        if gap>0:
            bids = [b for g in GOODS for b in offers(game,state,key,g,1,'buy',automatic=True)
                    if b['days']<=20 and b['cash']+b['fee']<=city.gold//4]
            if bids:
                dispatch(state,min(bids,key=lambda b:(b['days'],b['cash']+b['fee'])),city)
                batch = workforce.index(state,p)
        elif (command_books.remaining(state,owner)>=3 and workforce.free(state,p,key,batch)>=20
              and operations.allowed(state,city,'development')):
            develop(state,city,pool['cities'][key])
