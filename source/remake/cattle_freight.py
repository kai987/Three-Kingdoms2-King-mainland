"""Ten-day cattle contracts. Buyer principal stays in escrow until receipt."""
from . import (agriculture as ag, cattle_market as cm, cattle_routes as routes,
               command_books, dynamic_diplomacy, route_hazards, route_network)
from .errors import GameError

FIELD = 'freight'
FLAG = 'cattle_freight'
PRICE = 60
MAX_STOCK = 30


def book(state):
    return state.extension.get(ag.FIELD,{}).get(FIELD)


def enable(state):
    if ag.mode(state)!=ag.OXEN or book(state) is not None:
        raise GameError('請先啟用官牛供應。')
    state.extension[ag.FIELD][FIELD] = dict(version=1, last=state.turn-1, next=1,
        contracts=[], markets={}, history=[], carrier=0, held={}, returned={})


def pending(state,key):
    return sum(r['amount'] for r in book(state)['contracts'] if r['target']==key and
               r['buyer']==state.cities[key].owner and not r['returning'])


def open_market(game,state,city,data):
    from .strategy import check_keys,check
    check_keys(data,'route','source','seller')
    check(book(state) is not None)
    with ag.reading_duty(game,state):
        offer = next((r for r in routes.markets(game,state,city) if
                      all(r[f]==data[f] for f in ('route','source','seller')) and not r['open']),None)
    if offer is None:
        raise GameError(cm.STALE)
    other = state.cities[offer['source']]
    for c in (city,other):
        if c.gold<PRICE or not command_books.can_spend(state,c.owner):
            raise GameError('開市須雙方各有 60 金和一張命令書。')
    for c in (city,other):
        command_books.spend(state,c,'strategy')
        c.gold -= PRICE
    book(state)['markets'][offer['route']] = {city.id:city.owner,other.id:other.owner}
    names = game.catalog.map_cities
    game._note(state,f"{names[other.id]['name']} ⇄ {names[city.id]['name']}　互市")


def dispatch(game,state,city,bid):
    from . import industry, workforce
    p = industry.pool(state)
    if p:
        workforce.require(state, p, bid['source'], workforce.drovers(bid['amount']))
    if city.gold<bid['total']:
        raise GameError(cm.STALE)
    command_books.spend(state,city,'strategy')
    pool = book(state)
    ledger = state.extension[ag.FIELD].setdefault('market',dict(year=state.year,sold={},bought={}))
    key = bid['source']
    ledger['sold'][key] = ledger['sold'].get(key,0)+bid['amount']
    city.gold -= bid['total']
    order = dict(id=pool['next'],buyer=city.owner,target=city.id,start=state.turn,elapsed=0,
                 node=key,step=0,days=bid['days'],paid=0,wait=0,reason='',returning=False,
                 **{k:bid[k] for k in ('seller','source','unit','amount','fee','legs')})
    pool['next'] += 1
    pool['contracts'].append(order)
    game._note(state,f"耕牛 #{order['id']}　發運 {bid['amount']} 屯 · {bid['days']} 日 · 金 {bid['total']}")


def execute(game,state,city,data):
    from .strategy import check_keys
    check_keys(data,'source','seller','unit','amount','fee','days','path')
    if any(type(data[k]) is not int for k in ('unit','amount','fee','days')):
        raise GameError(cm.STALE)
    with ag.reading_duty(game,state):
        for bid in cm.offers(game,state,city):
            if (all(bid[k]==data[k] for k in ('source','seller','unit','amount','fee','days')) and
                    data['path']==[s['route'] for s in bid['legs']]):
                dispatch(game,state,city,bid)
                return
    raise GameError(cm.STALE)


def _credit(state,owner,town,value):
    if not value:
        return
    city = state.cities[town]
    if city.owner!=owner:
        city = next((c for c in state.cities.values() if c.owner==owner),None)
    if city:
        amount = min(100000000-city.gold,value)
        city.gold += amount
        value -= amount
    if value:
        held = book(state)['held']
        held[owner] = held.get(owner,0)+value


def _pay(pool,row,amount):
    pool['carrier'] += amount-row['paid']
    row['paid'] = amount


def _finish(game,state,row):
    pool = book(state)
    amount,principal = row['amount'],row['unit']*row['amount']
    if row['returning']:
        _credit(state,row['buyer'],row['target'],principal+row['fee']-row['paid'])
        returned = pool['returned']
        returned[row['seller']] = returned.get(row['seller'],0)+amount
        status = 'returned'
    else:
        _pay(pool,row,row['fee'])
        bought = state.extension[ag.FIELD]['market']['bought']
        bought[row['target']] = bought.get(row['target'],0)+amount
        _credit(state,row['seller'],row['source'],principal)
        if 'city_revenue' in state.extension:
            from . import city_revenue
            city_revenue.delivered(state,row,principal,row['paid'])
        dynamic_diplomacy.record_trade(state,row['buyer'],row['seller'])
        status = 'received'
    receipt = {k:row[k] for k in ('id','source','target','buyer','seller','start','amount','paid','unit')}
    pool['history'].append(dict(receipt,status=status,turn=state.turn))
    del pool['history'][:-64]
    if state.player in (row['buyer'],row['seller']):
        text = '退回' if row['returning'] else '交割'
        game._note(state,f"耕牛 #{row['id']}　{text} {amount} 屯 · 運費 {row['paid']}")


def _replace(row,path,market):
    days,_ = routes.cost(path,row['amount'],market)
    row.update(legs=routes.schedule(path,market),step=0,days=days,elapsed=0,wait=0,reason='')


def recall(game,state,row):
    # Return from the last reached town. A ship without a return lane must wait.
    if row['node']==row['source']:
        row.update(returning=True,wait=0,reason='')
        return
    graph = routes.network(game,state,row['seller'])
    paths = routes.search(game,state,row['source'],graph).get(row['node'],())
    options = routes.best(state,paths,row['amount'])
    if not options:
        raise GameError('暫無可用返程。')
    _,_,path,market = options[0]
    row['returning'] = True
    _replace(row,path,market)


def respond(game,state,city,data):
    from .strategy import check_keys,check
    check_keys(data,'contract')
    pool = book(state)
    check(pool is not None and type(data['contract']) is int)
    row = next((r for r in pool['contracts'] if r['id']==data['contract']),None)
    check(row and row['buyer']==city.owner and row['wait']>=2 and not row['returning'])
    if data['action']=='extend_cattle':
        row['wait'] = 0
        return
    with ag.reading_duty(game,state):
        recall(game,state,row)


def _blocked(state,row,graph,step):
    if not row['returning']:
        if state.cities[row['target']].owner!=row['buyer']:
            return 'ownership'
        if not routes.terms(state,row['buyer'],row['seller'],graph):
            return 'relations'
    edge = graph.edges.get((row['node'],step['route']))
    if not edge or edge.target!=step['city']:
        return graph.refusals.get(step['route'],'closed')
    if row['step']+1<len(row['legs']) and state.cities[edge.target].owner not in graph.transit:
        return 'passage'
    return ''


def _advance(game,state,row):
    if row['returning'] and row['node']==row['source']:
        return True
    graph = routes.network(game,state,row['seller'] if row['returning'] else row['buyer'])
    days = 10
    while row['step']<len(row['legs']):
        step = row['legs'][row['step']]
        if not days and step['until']>row['elapsed']:
            break
        reason = _blocked(state,row,graph,step)
        if reason and reason not in ('ownership','relations') and not row['returning']:
            paths = routes.search(game,state,row['target'],graph).get(row['node'],())
            for fee,duration,alt,market in routes.best(state,paths,row['amount']):
                if fee<=row['fee']-row['paid'] and duration<=row['days']-row['elapsed']:
                    _replace(row,alt,market)
                    step = row['legs'][0]
                    reason = ''
                    break
        if reason:
            row['reason'] = reason
            row['wait'] += 1
            if row['wait']>=2 and not row['returning'] and state.player!=row['buyer']:
                try:
                    recall(game,state,row)
                except GameError:
                    pass
            return False
        row.update(reason='',wait=0)
        spent = min(days,step['until']-row['elapsed'])
        days -= spent
        row['elapsed'] += spent
        if not row['returning']:
            paid = row['fee']*row['elapsed']//row['days']
            _pay(book(state),row,max(row['paid'],paid))
        if row['elapsed']<step['until']:
            break
        row['node'] = step['city']
        row['step'] += 1
    return row['step']==len(row['legs'])


def settle(game,state):
    pool = book(state)
    if pool is None or pool['last']>=state.turn:
        return
    pool['last'] = state.turn
    for key,ends in list(pool['markets'].items()):
        if any(state.cities[k].owner!=owner for k,owner in ends.items()):
            del pool['markets'][key]
    if pool['held']:
        # Pay outstanding balances only to their original faction, never to
        # the new owner of a conquered town.
        for city in state.cities.values():
            held = pool['held'].get(city.owner,0)
            if held and city.gold<100000000:
                pool['held'].pop(city.owner)
                _credit(state,city.owner,city.id,held)
                if not pool['held']:
                    break
    if not pool['contracts']:
        return
    # Freeze commercial access for simultaneous movement. Trade goodwill is
    # recorded only after every carrier has finished this interval.
    with ag.reading_duty(game,state):
        arrived = [r for r in pool['contracts'] if _advance(game,state,r)]
    if arrived:
        done = {r['id'] for r in arrived}
        pool['contracts'] = [r for r in pool['contracts'] if r['id'] not in done]
        for r in arrived:
            _finish(game,state,r)


def validate(game,state,pool):
    def valid(test):
        if not test:
            raise ValueError('Cattle freight')
    def number(x,low=0,high=1000000000):
        return type(x) is int and low<=x<=high
    valid(ag.mode(state)==ag.OXEN and isinstance(pool,dict) and
          set(pool)=={'version','last','next','markets','contracts','history','held','returned','carrier'}
          and type(pool['version']) is int and pool['version']==1 and number(pool['next'],1)
          and number(pool['last'],state.turn-1,state.turn-1) and number(pool['carrier'])
          and isinstance(pool['markets'],dict) and isinstance(pool['history'],list)
          and len(pool['history'])<=64 and isinstance(pool['contracts'],list))
    for table in (pool['held'],pool['returned']):
        valid(isinstance(table,dict) and all(k in game.catalog.factions and number(v,1) for k,v in table.items()))
    if pool['markets'] or pool['contracts']:
        routes_in_map = game.catalog.data['travel_routes']+game.catalog.data.get('exploration_routes',[])
        edges = {e['id']:e for e in route_network.variants(routes_in_map)}
    for route,pair in pool['markets'].items():
        edge = edges.get(route)
        valid(edge and edge['mode']=='land' and isinstance(pair,dict) and set(pair)=={edge['from'],edge['to']}
              and set(pair)<=state.cities.keys() and len(set(pair.values()))==2 and
              all(k in game.catalog.factions and k!='neutral' for k in pair.values()) and
              routes.shared(game,routes.leg(game,edge,edge['from'],edge['to'])))
    ids = set()
    common = {'id','buyer','seller','target','source','amount','unit','start'}
    totals = {}
    for active,rows in ((False,pool['history']),(True,pool['contracts'])):
        for row in rows:
            valid(isinstance(row,dict) and common<=row.keys() and number(row['id'],1,pool['next']-1)
                  and row['id'] not in ids and number(row['amount'],1,cm.YEARLY)
                  and row['source'] in ag.OX_DISTRICTS and row['source'] in state.cities and row['target'] in state.cities
                  and row['buyer']!=row['seller'] and all(row[k] in game.catalog.factions and row[k]!='neutral'
                  for k in ('buyer','seller')) and number(row['start'],1,state.turn)
                  and type(row['unit']) is int and row['unit'] in (12,15,18) and number(row.get('paid'),0,routes.MAX_COST))
            ids.add(row['id'])
            if not active:
                valid(set(row)==common|{'turn','status','paid'} and row['status'] in ('received','returned')
                      and number(row['turn'],row['start'],state.turn))
                continue
            valid(set(row)==common|{'fee','paid','step','legs','days','reason','elapsed','node','wait','returning'}
                  and number(row['fee'],row['paid'],routes.MAX_COST) and number(row['days'],1,routes.MAX_DAYS)
                  and number(row['elapsed'],0,row['days']-1) and type(row['returning']) is bool
                  and number(row['wait']) and row['reason'] in ('','ownership','relations','storm','blockade','battle','closed','passage')
                  and isinstance(row['legs'],list) and number(row['step'],0,len(row['legs'])-1)
                  and row['node'] in state.cities and 'market' in state.extension[ag.FIELD])
            prior = 0
            start = None
            path = []
            for j,step in enumerate(row['legs']):
                valid(isinstance(step,dict) and set(step)=={'route','city','until','mode'} and step['route'] in edges)
                edge = edges[step['route']]
                a,b = edge['from'],edge['to']
                valid(step['city'] in (a,b) and number(step['until'],prior,row['days']) and step['mode']==edge['mode'])
                entry = a if step['city']==b else b
                valid(entry in state.cities and step['city'] in state.cities and
                      route_hazards._python_route_allowed(game.catalog.data,edge,entry,step['city']))
                path.append(routes.leg(game,edge,entry,step['city']))
                valid((j==0 or start==entry) and (j!=row['step'] or row['node']==entry and prior<=row['elapsed']<step['until']))
                prior,start = step['until'],step['city']
            # A market can close after dispatch. Validate the locked schedule,
            # without substituting today's clearance or access permissions.
            valid(row['legs']==routes.schedule(path,False) or
                  routes.shared(game,path[0]) and row['legs']==routes.schedule(path,True))
            valid(prior==row['days'] and start==(row['source'] if row['returning'] and row['node']!=row['source'] else row['target']))
            if not row['returning']:
                k=row['target']
                totals[k] = totals.get(k,0)+row['amount']
                valid(totals[k]+state.extension[ag.FIELD]['market']['bought'].get(k,0)<=MAX_STOCK)


def view(game,state):
    if ag.mode(state)!=ag.OXEN:
        return None
    pool = book(state)
    if pool is None:
        return dict(enabled=False)
    with ag.reading_duty(game,state):
        markets = {k:rows for k,c in state.cities.items() if c.owner==state.player
                   and (rows:=routes.markets(game,state,c))}
    return dict(enabled=True,markets=markets,held=pool['held'].get(state.player,0),contracts=[
        row.copy() for row in pool['contracts'] if state.player in (row['buyer'],row['seller'])],
        history=[r.copy() for r in pool['history'] if state.player in (r['buyer'],r['seller'])][-12:])
