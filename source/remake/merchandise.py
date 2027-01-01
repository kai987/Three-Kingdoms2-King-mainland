"""City-to-city shipments. The two halves of a swap settle atomically."""
from . import grain_rotation
from collections import defaultdict
from collections.abc import Mapping
from fractions import Fraction as F
from functools import lru_cache
from math import ceil

from . import (agriculture as ag, cattle_freight, cattle_routes as roads, command_books,
               dynamic_diplomacy, grain_delivery, industry as ind, mining, public_granary, workforce, strategy)
from .industry import require, natural, stock, change, note, PRICE

PAYMENT = ('grain','silk','brocade','salt','iron','timber','spice') + mining.BARTER
LIGHT = {'silk','brocade','tea','spice','rope','rattan','hide'}
HEAVY = {'timber','iron','tools','grain','catapult','woodox','horsecart'} | set(mining.COST) | {'copper','bronze','lead','tin'}
POLICIES = ('gold','grain_silk','wuzhu','hundred','five_hundred','thousand','repeal')


def currency(owner,date,chengdu,historical):
    if not historical:
        return 'gold'
    if owner=='wei':
        return 'wuzhu' if date>=22704 else 'grain_silk' if date>=22101 else 'gold'
    if owner=='shu' and chengdu and date>=21406:
        return 'hundred'
    if owner=='wu':
        return ('repeal' if date>=24601 else 'thousand' if date>=23801 else
                'five_hundred' if date>=23601 else 'gold')
    return 'gold'


def policies(game,state,p):
    seats = {}
    for k,c in state.cities.items():
        if c.owner in ('wei','shu','wu'):
            seats.setdefault(c.owner,k)
    historical = game.catalog.data['main_scenario']['group']!='if'
    for owner,key in seats.items():
        mode = currency(owner,state.year*100+state.month,
                        getattr(state.cities.get('shujun'),'owner',None)=='shu',historical)
        if p['policy'].get(owner,'gold')!=mode:
            note(state,p,owner,key,'currency',mode)
            game._note(state,'貨幣政策 · '+{'grain_silk':'魏罷錢，穀帛交易','wuzhu':'魏復五銖',
                'hundred':'蜀直百錢','five_hundred':'吳大泉五百','thousand':'吳大泉當千',
                'repeal':'吳罷大錢','gold':'恢復常制'}[mode])
        p['policy'][owner]=mode


# Ports accepting aromatics in exchange for other goods. This does not
# create inventory, waive access checks or remove the return journey.
SOUTHERN_PORTS = frozenset(('jiaozhi','hepu','nanhai','linyi','funan','oceo','jinlin','dunxun'))


def accepted(p,seller):
    base = customary(p,seller)
    if p['stage'] < 8:
        return base
    if seller.id in SOUTHERN_PORTS and 'spice' not in base:
        base += ('spice',)
    payments = base + mining.BARTER
    if seller.id == 'jinlin':
        # Show weighed silver first among otherwise equivalent swaps.
        return ('silver',) + tuple(g for g in payments if g != 'silver')
    return payments


def customary(p,seller):
    mode = p['policy'].get(seller.owner,'gold')
    if mode=='grain_silk':
        return ('grain','silk','brocade','iron')
    if mode in ('five_hundred','thousand','repeal'):
        return ('silk','salt','grain','timber','brocade')
    if mode=='hundred':
        return ('brocade','salt','grain','silk')
    if seller.owner in ('wei','shu','wu'):
        return {'wei':('grain','silk','iron'),'shu':('brocade','salt','grain'),
                'wu':('silk','salt','grain','timber')}[seller.owner]
    if ind.economic_regions.region(seller.id)=='northwest' and seller.id not in ind.RANCH:
        return ('silk','spice','brocade','grain')
    return ('grain','silk','iron','brocade')


def rate(p,seller,good):
    mode = p['policy'].get(seller.owner,'gold')
    premium = ((mode=='grain_silk' and good in ('grain','silk')) or
               (mode=='hundred' and good in ('brocade','salt')) or
               (mode in ('five_hundred','thousand') and good in ('grain','salt','silk')))
    return PRICE[good]+(2 if premium else 0)


def profile(good):
    if good in strategy.HULLS:
        return strategy.HULLS[good][4]
    if good=='livestock':
        return 'herd'
    return 'light' if good in LIGHT else 'heavy' if good in HEAVY else 'normal'


@lru_cache(maxsize=32768)
def adjusted(edge,kind,land,sea,wind):
    speed = {'heavy':12,'light':22,'herd':15}.get(kind,20)
    days = edge.days + F(str(land))*(F(1,speed)-F(1,15))
    if sea:
        days += F(str(sea))*(F(1,70+wind*10)-F(1,70))
    return edge._replace(days=days)


class _FreightEdges(Mapping):
    def __init__(self, edges, data, kind, month):
        self.base, self.data, self.kind = edges, data, kind
        self.wind = 1 if 5 <= month <= 9 else -1
        self.water = kind in ('both', 'river', 'sea')
        self.priced = {}

    def allows(self, edge):
        return not self.water or edge.mode != 'land' and self.kind in ('both', edge.mode)

    def __getitem__(self, key):
        if key not in self.priced:
            edge = self.base[key]
            if not self.allows(edge):
                raise KeyError(key)
            raw = self.data[edge.key]
            wind = self.wind if raw['from'] == edge.source else -self.wind
            self.priced[key] = adjusted(edge, self.kind, raw['land_km'], raw['sea_km'], wind)
        return self.priced[key]

    def __iter__(self):
        return (k for k, e in self.base.items() if self.allows(e))

    def __len__(self):
        return sum(1 for _ in self) if self.water else len(self.base)


class _Inbound(Mapping):
    def __init__(self, incoming, edges):
        self.base, self.edges, self.rows = incoming, edges, {}

    def __getitem__(self, target):
        if target not in self.rows:
            self.rows[target] = [self.edges[e.source, e.key] for e in self.base.get(target, ())
                                 if self.edges.allows(e)]
        if not self.rows[target]:
            raise KeyError(target)
        return self.rows[target]

    def __iter__(self):
        return (k for k, row in self.base.items() if any(self.edges.allows(e) for e in row))

    def __len__(self):
        return sum(1 for _ in self)


def graph(game,state,owner,good):
    """Within a read pass, reuse rights and directed distances by transport class."""
    kind = profile(good)
    memo = ag.batch_cache(game,state)
    key = ('industry',owner,kind)
    if key in memo:
        return memo[key]
    base = roads.network(game,state,owner)
    # Distinct realms often have the same physical closures. Share only
    # adjusted edges, never transit permissions or the searched frontier.
    physical = ('freight', id(base.edges), kind)
    if physical in memo:
        incoming, edges = memo[physical]
        memo[key] = base._replace(inbound=incoming, edges=edges, profile=kind)
        return memo[key]
    data = memo.get('route_data')
    if data is None:
        data = {e['id']:e for e in game._known_routes(state)}
    # A reverse search usually visits only a small part of the atlas.
    # Resolve the very same edge for direct lookups and inbound paths.
    edges = _FreightEdges(base.edges, data, kind, state.month)
    incoming = _Inbound(base.inbound, edges)
    memo[physical] = incoming, edges
    memo[key] = roads.Network(owner,incoming,edges,base.transit,base.conflicts,base.refusals,kind)
    return memo[key]


def available(p,c,g):
    return max(0,(c.grain-1500)//100) if g=='grain' else stock(p['towns'][c.id],g)


def quota(p,source,buyer,good):
    r = p['towns'][source.id]
    amount = available(p,source,good)
    if source.owner==buyer:
        return amount
    policy = ind.policy(r,good)
    if policy['partner'] and policy['partner']!=buyer:
        return 0
    return max(0,min(amount-policy['reserve'],policy['limit']-r['used'].get(good,0)))


def space(p,city,g,holds):
    if g=='grain':
        return max(0,(100000000-city.grain)//100-holds.get((city.id,g),0))
    return ind.room(p,city.id,g,holds)


_WEIGHTS = {'heavy': F(3, 2), 'light': F(1, 2)}


def paths(game,state,buyer,a,b,good,amount,*,back=False):
    net = graph(game,state,buyer,good)
    all_paths = roads.search(game,state,b,net).get(a,())
    if not all_paths:
        return []
    # The transit graph and privileges belong to one read-only market
    # inquiry. Different goods can use the same class and cargo weight.
    memo = ag.batch_cache(game, state)
    key = ('cargo_quotes', buyer, a, b, net.profile, amount)
    if key in memo:
        result = memo[key]
        return list(result[:1] if back else result)
    load = amount * _WEIGHTS.get(net.profile, 1)
    options = []
    for path in all_paths:
        fair = roads.privileged(state,path[0])
        days,fee = roads.cost(path,load,fair)
        if days<=roads.MAX_DAYS and fee<=roads.MAX_COST:
            options.append((fee,days,path,fair))
    if not options:
        memo[key] = ()
        return []
    low = min(options)
    early = min(options,key=lambda v:(v[1],v[0],v[2]))
    memo[key] = (low,) if low==early else (low,early)
    return list(memo[key][:1] if back else memo[key])


def consignment(path,good,amount):
    fee,days,edges,fair = path
    return {'from':edges[0].source,'to':edges[-1].target,'good':good,'amount':amount,
            'legs':roads.schedule(edges,fair),'days':days,'fee':fee,'market':fair}


def price(p,seller,buyer,good,terms):
    if seller.owner==buyer.owner:
        return 0
    factor = {'normal':0,'friendly':1,'commerce':2}[terms]
    if good in ('tools','silk'):
        return {'tools':(12,10,8),'silk':(30,25,20)}[good][factor]
    return PRICE[good]*(100-5*factor)//100


def harbour_capacity(game,state):
    """Index once per inquiry; a new order always starts a new read scope."""
    memo=ag.batch_cache(game,state)
    if 'harbours' not in memo:
        occupied=defaultdict(int)
        local=set()
        council=state.extension[strategy.KEY]
        for f in council['fleets'].values():
            occupied[f['base']]+=1
            local.add((f['owner'],f['base']))
            if f['mission']=='rebase':
                occupied[f['target']]+=1
        for order in council[ind.FIELD]['orders']:
            if order['cargo'][0]['good'] in strategy.HULLS and not order['returning']:
                occupied[order['target']]+=1
        memo['harbours']=(occupied,local)
    return memo['harbours']


def quotes(game,state,p,buyer,seller,good,n,holds,*,barter=True,batch=None,inbound=None):
    if not natural(n,1,3) or good not in ind.goods(p) or buyer.id==seller.id:
        return []
    if seller.owner=='neutral' or buyer.owner=='neutral':
        return []
    if p['stage'] >= 8:
        batch = batch or workforce.index(state, p)
        if workforce.free(state, p, seller.id, batch) < workforce.shipment(n):
            return []
    if good in strategy.HULLS:
        occupied,stationed = harbour_capacity(game,state)
        slots = max(1,p['towns'][buyer.id]['yard'])
        if n!=1 or occupied.get(buyer.id,0)>=slots:
            return []
    ledger = grain_delivery.snapshot(game,state,p) if grain_delivery.FIELD in state.extension else None
    if ledger and good == 'grain':
        if ledger(seller)['lots'] < n or ledger(buyer)['room'] < n * grain_delivery.SIZE:
            return []
    elif available(p,seller,good)<n or space(p,buyer,good,holds)<n:
        return []
    net = roads.network(game,state,buyer.owner)
    local = buyer.owner==seller.owner
    terms = ('internal',0) if local else roads.terms(state,buyer.owner,seller.owner,net)
    if not terms:
        return []
    row=p['towns'][seller.id]
    if quota(p,seller,buyer.owner,good)<n:
        # A computer port can explicitly offer a spare ship after equipping its own fleet.
        if not (p['stage']>=7 and good=='fighter' and not local and seller.owner!=state.player
                and terms[0] in ('friendly','commerce') and row['yard']>=2
                and good not in row['exports'] and not row['used'].get(good)
                and stock(row,good)>=n and (seller.owner,seller.id) in stationed):
            return []
    value = price(p,seller,buyer,good,terms[0])
    if good == 'grain' and not local:
        value = grain_rotation.discount(state, seller, value)
    if 'market' in p and good != 'grain' and not local:
        from . import civilian_market as cm
        inbound = cm.incoming(p) if inbound is None else inbound
        def local_rate(c):
            return cm.factor(cm.climate(game,state,c), good, cm.supply(p,c.id,good,inbound),
                             any(c.owner in pair for pair in net.conflicts))
        ask, demand = local_rate(seller), local_rate(buyer)
        value = cm.scaled(value, (ask+demand)//2)
    minimum = ind.policy(p['towns'][seller.id],good)['profit']
    if not local and (seller.gold+value*n>100000000 or value*n>1000):
        return []
    if not local and minimum:
        costs = mining.reference_costs(batch.hosts.get(seller.id, ()), 5 <= state.month <= 8,
                                       mining.wu_salt(state, seller.id)) if batch else {}
        if value-estimate(good,p['stage'],costs)<minimum:
            return []
    out = paths(game,state,buyer.owner,seller.id,buyer.id,good,n)
    if not out:
        return []
    payments = [('',0,0,None)]
    if not local and barter and p['stage']>=6:
        for g in accepted(p,seller):
            if g==good:
                continue
            worth = rate(p,seller,g)
            limit = min(value*n//worth,quota(p,buyer,seller.owner,g),space(p,seller,g,holds),3)
            if ledger and g=='grain' and limit:
                limit = min(limit, ledger(buyer)['lots'], ledger(seller)['room']//grain_delivery.SIZE)
            if not limit:
                continue
            back = paths(game,state,seller.owner,buyer.id,seller.id,g,limit,back=True)
            if back:
                payments.append((g,limit,worth,consignment(back[0],g,limit)))
    if batch and len(payments) > 1:
        people = workforce.free(state, p, buyer.id, batch)
        payments = [item for item in payments if not item[1] or workforce.shipment(item[1]) <= people]
    result = []
    for path in out:
        main = consignment(path,good,n)
        for token,units,rate_each,other in payments:
            cargo = [main] if not other else [main,other]
            fee = sum(v['fee'] for v in cargo)
            amount = value*n-units*rate_each
            days = max(v['days'] for v in cargo)
            result.append(dict(source=seller.id,buyer=buyer.owner,seller=seller.owner,target=buyer.id,
                good=good,unit=value,amount=n,payment=token,units=units,cash=amount,
                days=days,fee=fee,cargo=cargo))
            if ledger:
                result[-1]['turns'] = grain_delivery.remaining_turns(
                    game, state, cargo, buyer.owner, seller.owner, True)
    if 'market' in p and good != 'grain' and not local:
        for offer in result:
            offer.update(sourceRate=ask, targetRate=demand)
    return result


def estimate(good,stage=7,costs=None):
    if stage>=8 and good in mining.COST:
        return (costs or {}).get(good, mining.COST[good])
    if good in mining.RECIPES and stage<8:
        return ceil(ind.COST[good]*85/100) if good in ind.COST else 0
    if good in strategy.HULLS:
        return strategy.HULLS[good][0]
    if good in ind.COST and good not in mining.RECIPES:
        return ceil(ind.COST[good]*85/100)
    if good in ind.RECIPES:
        return ind.RECIPES[good][2]+sum(estimate(g,stage,costs)*n for g,n in ind.RECIPES[good][3].items())
    return {'horses':36,'pack':24,'grain':0}.get(good,0)


def suppliers(state,p):
    rows = defaultdict(list)
    for k,r in p['towns'].items():
        c = state.cities[k]
        if c.owner=='neutral':
            continue
        for g in r['stock']:
            rows[g].append(c)
        if p['stage']>=4 and c.grain>=1600:
            rows['grain'].append(c)
    return rows


def buyers(game,state,p,seller,good,n,holds,target=None,*,batch=None):
    """Re-check actual demand, treasury and directed trade rights on sale."""
    if available(p,seller,good)<n:
        return
    batch = batch or workforce.index(state, p)
    if 'market' in p and good != 'grain':
        from . import civilian_market as cm
        inbound = cm.incoming(p)
        for key in ([target] if target else sorted(state.cities)):
            buyer = state.cities[key]
            if buyer.owner in ('neutral',seller.owner) or buyer.gold < 500:
                continue
            if cm.supply(p,key,good,inbound)+n > cm.target(cm.climate(game,state,buyer),good):
                continue
            ceiling = cm.budget(state,buyer)
            if not ceiling:
                continue
            for bid in quotes(game,state,p,buyer,seller,good,n,holds,barter=False,batch=batch,inbound=inbound):
                if bid['days'] <= cm.MAX_DAYS and bid['cash']+bid['fee'] <= ceiling:
                    yield bid
        return
    net = roads.network(game,state,seller.owner)
    adjacent = sorted({e.target for e in net.edges.values() if e.source==seller.id})
    for key in adjacent:
        buyer = state.cities[key]
        if target and target!=key or buyer.owner in ('neutral',seller.owner):
            continue
        if buyer.gold<500 or available(p,buyer,good)+holds.get((key,good),0)+n> (1 if good in strategy.HULLS else 3):
            continue
        for bid in quotes(game,state,p,buyer,seller,good,n,holds,barter=False,batch=batch):
            if buyer.gold>=500+bid['cash']+bid['fee']:
                yield bid


def inquiry(game,state,city_id,good,n,direction='buy'):
    p = ind.pool(state)
    require(direction in ('buy','sell') and p and type(city_id) is str and city_id in state.cities and
            state.cities[city_id].owner==state.player and good in ind.goods(p) and natural(n,1,3))
    c = state.cities[city_id]
    holds = ind.incoming(p)
    bids = []
    with ag.reading_duty(game,state):
        if direction=='sell':
            return list(buyers(game,state,p,c,good,n,holds))
        batch = workforce.index(state, p)
        inbound = None
        if 'market' in p:
            from . import civilian_market
            inbound = civilian_market.incoming(p)
        for seller in suppliers(state,p)[good]:
            bids.extend(quotes(game,state,p,c,seller,good,n,holds,batch=batch,inbound=inbound))
    return sorted(bids,key=lambda v:(v['cash']+v['fee'],v['days'],v['source']))


def remove(p,source,g,n):
    if g=='grain':
        require(source.grain>=100*n)
        source.grain -= 100*n
    else:
        change(p['towns'][source.id],g,-n)


def dispatch(state,p,bid,escort=False,aid='',*,sale=False,routine_batch=None,freight_grant=0,
             diplomatic_batch=None,contract_batch=None,private=None,private_batch=None):
    seller,buyer = (state.cities[bid[k]] for k in ('source','target'))
    require(type(escort) is bool and (not escort or p['stage']>=7))
    row = p['towns'][buyer.id]
    if p['stage'] >= 8:
        batch = private_batch or diplomatic_batch or routine_batch or contract_batch or workforce.index(state, p)
        for leg in bid['cargo']:
            workforce.require(state, p, leg['from'], workforce.shipment(leg['amount']), batch)
    surcharge = 5 if escort else 0
    if aid:
        require(aid in ind.MACHINES and stock(row,aid)>0 and
                any(s['mode']=='land' for s in bid['cargo'][0]['legs']))
        ind.consume(row,aid,1)
    discount = min(bid['fee']//3,10) if aid else 0
    due = bid['cash']+bid['fee']-discount+surcharge
    if freight_grant:
        require(routine_batch is not None and state.extension.get('fiscal_balance') == 4
                and seller.owner == buyer.owner and type(freight_grant) is int
                and 0 < freight_grant <= due <= bid['fee'] + surcharge and seller.gold >= freight_grant)
    require(private or buyer.gold>=due-freight_grant,'到岸資金不足。')
    if private:
        from . import civilian_market
        require(private_batch and not (sale or aid or escort or freight_grant or diplomatic_batch or routine_batch))
        civilian_market.reserve(state, p, buyer, private)
    elif diplomatic_batch is not None:
        # diplomacy.execute owns the single book and the envoy action.
        require(state.extension.get(grain_delivery.FIELD)==2 and bid['good']=='grain'
                and routine_batch is None and not (aid or escort or freight_grant) and len(bid['cargo'])==1)
    elif routine_batch is None:
        command_books.spend(state,seller if sale else buyer,'strategy')
    else:
        require(state.extension.get('fiscal_balance') in (3, 4) and bid['good']=='grain'
                and not sale and escort and not aid and len(bid['cargo'])==1)
    if not private:
        buyer.gold -= due - freight_grant
    seller.gold -= freight_grant
    p['carrier']+=surcharge
    cargo = []
    for i,shipment in enumerate(bid['cargo']):
        c = state.cities[shipment['from']]
        g,n = shipment['good'],shipment['amount']
        if g == 'grain':
            grain_rotation.load(state, f"trade:{p['next']}:{i}", c, 100*n)
        remove(p,c,g,n)
        if buyer.owner!=seller.owner:
            ind.count(p['towns'][c.id],'used',g,n)
        cut = min(shipment['fee'],discount)
        discount-=cut
        cargo.append(dict(shipment,fee=shipment['fee']-cut,node=c.id,step=0,elapsed=0,paid=0))
    order = dict(id=p['next'],start=state.turn,buyer=buyer.owner,seller=seller.owner,source=seller.id,
                 target=buyer.id,cash=bid['cash'],cargo=cargo,escort=escort,wait=0,reason='',returning=False)
    p['next']+=1
    if grain_delivery.FIELD in state.extension:
        order['freightGrant'] = freight_grant
    if private:
        order['private'] = private
    p['orders'].append(order)
    note(state,p,buyer.owner,buyer.id,'shipped',bid['good'],bid['amount'])


def execute(game,state,p,city,data):
    op = data['op']
    if op in ('recall','extend'):
        strategy.check_keys(data,'op','id')
        entry = next((r for r in p['orders'] if r['id']==data['id']),None)
        require(natural(data['id'],1) and entry and 'private' not in entry and entry['buyer']==city.owner and entry['wait']>=2
                and not entry['returning'])
        if op=='extend':
            entry['wait']=0
        else:
            with ag.reading_duty(game,state):
                require(turn_back(game,state,entry),'尚無合法返程。')
        return
    from . import supply_contracts
    if op=='cancel_supply':
        strategy.check_keys(data,'op','id')
        return supply_contracts.cancel(p,city.owner,data['id'])
    strategy.check_keys(data,'op','bid','escort','aid',*(['months'] if 'months' in data else []))
    q = data['bid']
    require(type(q) is dict and isinstance(q.get('source'),str) and q['source'] in state.cities and
            type(q.get('good')) is str and natural(q.get('amount'),1,3) and
            isinstance(data['aid'],str) and type(data['escort']) is bool)
    seller = state.cities[q['source']]
    with ag.reading_duty(game,state):
        sale = op=='sell'
        if sale:
            require(seller.id==city.id and not data['escort'] and not data['aid'] and
                    type(q.get('target')) is str and q['target'] in state.cities)
            choices = buyers(game,state,p,city,q['good'],q['amount'],ind.incoming(p),q['target'])
        else:
            choices = quotes(game,state,p,city,seller,q['good'],q['amount'],ind.incoming(p))
        chosen = next((v for v in choices if v==q),None)
        require(op in ('buy','sell') and chosen,'報價或庫存已變動，請重新查價。')
        if 'months' in data:
            supply_contracts.check(p,data['months'],chosen,data['aid'])
        dispatch(state,p,chosen,data['escort'],data['aid'],sale=sale)
        if 'months' in data:
            supply_contracts.register(state,p,chosen,data['months'],sale,data['escort'])


def turn_back(game,state,r):
    revised = []
    for i,item in enumerate(r['cargo']):
        if item['node']==item['from']:
            revised.append(dict(item,step=0,elapsed=0,legs=[],days=0))
            continue
        owner = r['seller'] if i==0 else r['buyer']
        weight = item['amount']
        if item['good']=='grain' and weight>3:
            from . import facilities
            weight = F(weight * grain_delivery.SIZE, facilities._rule(game, 'trade_batch_grain'))
        options = paths(game,state,owner,item['node'],item['from'],item['good'],weight,back=True)
        if not options:
            return False
        way = consignment(options[0],item['good'],item['amount'])
        revised.append(dict(item,legs=way['legs'],days=way['days'],elapsed=0,step=0))
    r.update(cargo=revised,returning=True,wait=0,reason='')
    return True


def move(game,state,p,r,i,item):
    if item['step']==len(item['legs']):
        return ''
    owner = r['buyer'] if (i==0)!=r['returning'] else r['seller']
    net = graph(game,state,owner,item['good'])
    left = 10
    while item['step']<len(item['legs']):
        step = item['legs'][item['step']]
        if not left and step['until']>item['elapsed']:
            break
        e = net.edges.get((item['node'],step['route']))
        final = item['step']==len(item['legs'])-1
        if not e or e.target!=step['city'] or not final and state.cities[e.target].owner not in net.transit:
            return net.refusals.get(step['route'],'closed')
        if p['stage']>=7 and not r['escort'] and item['elapsed']==0 and state.turn==r['start'] and len(item['legs'])>1:
            if not patrolled(game,state,owner,e.key):
                return 'guard'
        use = min(left,step['until']-item['elapsed'])
        left-=use
        item['elapsed']+=use
        if not r['returning']:
            paid = item['fee']*item['elapsed']//item['days']
            earned = paid-item['paid']
            if earned and game.catalog.data.get('historic_roads'):
                from . import road_stations
                earned -= road_stations.toll(state,step['route'],item['paid'],paid)
            p['carrier']+=earned
            item['paid']=paid
        if item['elapsed']<step['until']:
            break
        item['step']+=1
        item['node']=step['city']
    return ''


def patrolled(game,state,owner,route):
    memo = ag.batch_cache(game,state)
    if 'patrols' not in memo:
        from . import operations, shipyards
        physical = operations.stage(state)
        absent = game._march_ids(state) if physical else ()
        def active(f):
            return (f['paid_turn']==state.turn and f['crew']==shipyards.CREW and not f['sealed']
                    and f['hp']>0 and f['captain'] not in absent and f['owner']==state.cities[f['base']].owner
                    and state.cities[f['target']].owner==f['enemy']
                    and operations.fit(state,state.cities[f['base']],f['captain']))
        memo['patrols'] = {(f['owner'],f['route']) for f in state.extension[strategy.KEY]['fleets'].values()
                           if f['mission']=='patrol' and not f['remaining'] and (not physical or active(f))}
    return (owner,route) in memo['patrols']


def put(state,p,owner,key,g,n,*,room=None,load=None):
    city = state.cities[key]
    if city.owner!=owner:
        name = owner+'|'+key+'|'+g
        if g == 'grain':
            grain_rotation.pack(state, 'claim:'+name, grain_rotation.unpack(state, load, 100*n))
        ind.count(p,'unclaimed',name,n)
    elif g=='grain':
        if grain_delivery.FIELD in state.extension:
            require(room is not None)
            added = min(n,room(city)//grain_delivery.SIZE)
        else:
            added = min(n,(100000000-city.grain)//100)
        claim = 'claim:'+owner+'|'+key+'|grain'
        if load and n > added:
            grain_rotation.pack(state, claim, grain_rotation.unpack(state, load, 100*(n-added)))
        grain_rotation.unload(state, load or claim, city, 100*added)
        city.grain+=100*added
        if n>added:
            ind.count(p,'unclaimed',owner+'|'+key+'|grain',n-added)
    else:
        change(p['towns'][key],g,n)


def finish(state,p,r,*,room=None):
    back = r['returning']
    cash = r['cash']
    for i,item in enumerate(r['cargo']):
        recipient = r['buyer'] if (i==0)!=back else r['seller']
        if back or 'private' not in r:
            put(state,p,recipient,item['from' if back else 'to'],item['good'],item['amount'],
                room=room, load=f"trade:{r['id']}:{i}")
        if back:
            cash+=item['fee']-item['paid']
    if 'private' in r:
        from . import civilian_market
        civilian_market.settle(state, p, r)
        cash = 0 if back else r['cash']
    elif back:
        # The receiving city funds the nonrefundable escort first. Return
        # unspent mileage to the contributing treasury up to its actual share.
        share = min(cash, r.get('freightGrant', 0))
        if share:
            cattle_freight._credit(state,r['seller'],r['source'],share)
        cattle_freight._credit(state,r['buyer'],r['target'],cash-share)
    elif r['seller']!=r['buyer']:
        cattle_freight._credit(state,r['seller'],r['source'],cash)
        if 'city_revenue' in state.extension:
            from . import city_revenue
            city_revenue.delivered(state,r,cash,sum(leg['paid'] for leg in r['cargo']))
        dynamic_diplomacy.record_trade(state,r['buyer'],r['seller'])
    first = r['cargo'][0]
    token = r['cargo'][1] if len(r['cargo'])>1 else None
    receipt = dict(id=r['id'],buyer=r['buyer'],seller=r['seller'],source=r['source'],target=r['target'],
                   turns=state.turn-r['start']+1,turn=state.turn,returned=back,good=first['good'],
                   amount=first['amount'],cash=cash,paid=sum(a['paid'] for a in r['cargo']),
                   payment=token['good'] if token else '',units=token['amount'] if token else 0)
    if 'private' in r:
        receipt['private'] = r['private']
    p['archive'].append(receipt)
    del p['archive'][:-64]
    for owner,k in ((r['buyer'],r['target']),(r['seller'],r['source'])):
        note(state,p,owner,k,'returned' if back else 'received',first['good'],first['amount'])


def advance(game,state,p):
    # This runs inside industry.tick's once-per-turn guard. Resolve in order,
    # reading physical room again after each successful unload.
    room = None
    if grain_delivery.FIELD in state.extension and (p['unclaimed'] or p['orders']):
        seats = public_granary.headquarters(game,state)
        def room(city):
            return public_granary.room(game,state,city,seats)
    if p['unclaimed']:
        holds=ind.incoming(p)
        for name,count in list(p['unclaimed'].items()):
            owner,key,g=name.split('|')
            city=state.cities[key]
            if city.owner!=owner:
                continue
            slots = room(city)//grain_delivery.SIZE if room and g=='grain' else space(p,city,g,holds)
            n=min(count,slots)
            if n>0:
                put(state,p,owner,key,g,n,room=room)
                p['unclaimed'][name]-=n
                if not p['unclaimed'][name]:
                    del p['unclaimed'][name]
    if not p['orders']:
        return
    done=[]
    with ag.reading_duty(game,state):
        for r in p['orders']:
            reason=''
            if not r['returning']:
                if state.cities[r['target']].owner!=r['buyer'] or state.cities[r['source']].owner!=r['seller']:
                    reason='ownership'
                elif r['buyer']!=r['seller'] and not roads.terms(state,r['buyer'],r['seller'],roads.network(game,state,r['buyer'])):
                    reason='relations'
            if not reason:
                for i,item in enumerate(r['cargo']):
                    stop = move(game,state,p,r,i,item)
                    reason = reason or stop
            arrived = not reason and all(a['step']==len(a['legs']) for a in r['cargo'])
            if room and arrived and not r['returning']:
                # Atomic barter. Do not credit either side or pay the supplier
                # until both halves can be received. Returns use unclaimed.
                from . import grain_market
                if any(a['good']=='grain' and (grain_market.available(state, a['to'], 'sell')
                       if 'private' in r else room(state.cities[a['to']])) < a['amount']*grain_delivery.SIZE
                       for a in r['cargo']):
                    reason='warehouse'
            if reason:
                r.update(wait=r['wait']+1,reason=reason)
                if r['wait']>=2 and not r['returning'] and (r['buyer']!=state.player or 'private' in r):
                    turn_back(game,state,r)
            else:
                r.update(wait=0,reason='')
                if arrived:
                    done.append(r)
                    if room:
                        finish(state,p,r,room=room)
    if done:
        if not room:
            for r in done:
                finish(state,p,r)
        ids = {r['id'] for r in done}
        p['orders'] = [r for r in p['orders'] if r['id'] not in ids]
