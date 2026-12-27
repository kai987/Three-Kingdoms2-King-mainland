"""Optional regional workshops and monthly contracts on live direct routes."""
from . import city_development, command_books, dynamic_diplomacy, economic_regions, route_network
from .strategy import check, check_keys, report

# Game commodities by economic district. These are not historical production data.
GOODS = dict(liaodong='horses', hebei='iron', zhongyuan='tools', guanzhong='iron', northwest='horses',
             hanzhong='timber', bashu='silk', jingxiang='timber', jianghuai='salt', jiangdong='silk',
             jingnan='tea', lingnan='spice', overseas='spice')
BATCH = 100
MIGRANTS = (100,500,1000)


def product(key):
    return GOODS.get(economic_regions.region(key),'tools')


def price(source, target):
    return 18 if product(source)==product(target) else 30


def partners(game,state,graph,owner):
    """One transit check per trading side. Never reuse across orders or turns."""
    allowed = {owner}
    if state.extension.get('diplomacy',{}).get('commerce'):
        allowed.update(c for c in game.catalog.factions if c not in ('neutral',owner)
                       and dynamic_diplomacy.remaining(state,'commerce',owner,c))
    return {k: [i for i in graph.get(k,()) if i in state.cities and state.cities[i].owner in allowed]
            for k,c in state.cities.items() if c.owner==owner}


def network(game,state,routes,owner,graph=None):
    denied = route_network.denied(game,state,owner)
    # A snapshot already has the physical graph. Rebuild only when rights remove legs.
    usable = [r for r in routes if r['id'] not in denied] if denied else routes
    if graph is None or len(usable)!=len(routes):
        graph = game._directional_neighbors(usable,{})
    return partners(game,state,graph,owner)


def view(game,state,routes,graph):
    return {key: dict(product=product(key), markets=[[i,price(key,i)] for i in targets])
            for key,targets in network(game,state,routes,state.player,graph).items()}


def migrate(game,state,home,other,amount):
    rows = state.extension['city_development']['cities']
    source, dest = rows[home.id], rows[other.id]
    check(home.owner==other.owner and type(amount) is int and amount in MIGRANTS)
    check(source['population']-amount>=1000 and dest['population']+amount<=city_development.LIMITS['population'])
    check(home.grain>=amount and home.gold>=amount//10)
    command_books.spend(state,home,'strategy')
    home.grain -= amount
    home.gold -= amount//10
    source['population'] -= amount
    dest['population'] += amount


def order(game,state,home,pool,data):
    works = pool.setdefault('works',{})
    row = works.get(home.id)
    action = data['action']
    if action=='workshop':
        check_keys(data)
        level = row['level'] if row else 0
        cost = (level+1)*150
        check(level<3 and home.gold>=cost)
        command_books.spend(state,home,'strategy')
        home.gold -= cost
        if row:
            row['level'] += 1
        else:
            works[home.id] = dict(owner=home.owner, level=1, stock=0, target='', buyer='')
        return
    if action=='close_trade':
        check_keys(data)
        check(row and row['target'])
        row.update(target='',buyer='')
        return
    check_keys(data,'target',*(['amount'] if action=='migrate' else []))
    target = data['target']
    check(isinstance(target,str) and target!=home.id and
          target in network(game,state,game._known_routes(state),home.owner)[home.id])
    other = state.cities[target]
    if action=='migrate':
        migrate(game,state,home,other,data['amount'])
        report(state,pool,home.owner,target,'migrate',data['amount'])
    else:
        check(row and row['owner']==home.owner and row['target']!=target)
        command_books.spend(state,home,'strategy')
        row.update(target=target,buyer=other.owner)


def synchronize(state,pool):
    for key,row in pool.get('works',{}).items():
        if state.cities[key].owner!=row['owner']:
            row.update(owner=state.cities[key].owner,target='',buyer='')
        if row['target'] and state.cities[row['target']].owner!=row['buyer']:
            report(state,pool,row['owner'],key,'invalid')
            row.update(target='',buyer='')


def month(game,state,pool,routes):
    """Settle once before monthly income. No credit for unavailable commerce."""
    works = pool.get('works')
    if not works or state.day!=21:
        return
    synchronize(state,pool)
    networks = {}
    metrics = state.extension['city_development']['cities']
    for key,row in sorted(works.items()):
        source = state.cities[key]
        if source.owner=='neutral':
            continue
        target = row['target']
        if target:
            if source.owner not in networks:
                networks[source.owner] = network(game,state,routes,source.owner)
            if target not in networks[source.owner][key]:
                report(state,pool,source.owner,key,'closed')
                continue
        # One batch per level, capped by actual inputs, storage and industry.
        units = min(row['level'],1+metrics[key]['industry']//250,source.grain//BATCH,12-row['stock'])
        row['stock'] += units
        source.grain -= units*BATCH
        if not target:
            continue
        buyer = state.cities[target]
        fee = price(key,target)
        field = 'land' if product(key) in ('tools','horses','salt','tea') else 'industry'
        cap = city_development.LIMITS[field]
        if field == 'land' and 'cropland' in metrics[target]:
            from . import farmland
            cap = farmland.limit(game, target)
        amount = min(row['stock'],row['level'],max(0,buyer.gold-500)//fee,
                     cap-metrics[target][field],
                     (100000000-source.gold)//fee)
        if amount<=0:
            report(state,pool,source.owner,key,'deferred')
            continue
        row['stock'] -= amount
        buyer.gold -= fee*amount
        source.gold += fee*amount
        metrics[target][field] += amount
        report(state,pool,source.owner,key,'sold',fee*amount)
        report(state,pool,buyer.owner,target,'purchased_'+field,amount)


def validate(game,state,pool,valid):
    works = pool.get('works',{})
    valid(isinstance(works,dict))
    for key,row in works.items():
        valid(key in state.cities and isinstance(row,dict) and set(row)=={'owner','level','stock','target','buyer'}
              and row['owner'] in game.catalog.factions and type(row['level']) is int and 1<=row['level']<=3
              and type(row['stock']) is int and 0<=row['stock']<=12 and isinstance(row['target'],str)
              and (row['target']==row['buyer']=='' or
                   row['target'] in state.cities and row['target']!=key and row['buyer'] in game.catalog.factions))
