"""Local spot purchases of draft teams. No change to the grain or convoy ledgers."""
from . import agriculture as ag, command_books, diplomacy, dynamic_diplomacy, route_network
from .errors import GameError

YEARLY = 4
LEGS = 3
STALE = '耕牛供應、路權或價格已變，請重新確認。'


def validate(state, ledger):
    if (ag.mode(state) != ag.OXEN or not isinstance(ledger, dict)
            or set(ledger) != {'year', 'sold', 'bought'} or type(ledger['year']) is not int
            or ledger['year'] != state.year):
        raise ValueError('Cattle market')
    for side in ('sold','bought'):
        if not isinstance(ledger[side], dict):
            raise ValueError('Cattle ledger')
        for key, n in ledger[side].items():
            if (key not in state.cities or type(n) is not int or n < 1 or not ag.uses_oxen(key)
                    or side == 'sold' and (key not in ag.OX_DISTRICTS or n > YEARLY)
                    or side == 'bought' and n > 30):
                raise ValueError('Cattle capacity')


def remaining(state, key):
    return YEARLY - state.extension[ag.FIELD].get('market', {}).get('sold', {}).get(key, 0)


def _network(game, state, owner):
    # Reverse delivery edges: purchases may cross water and must respect direction.
    from .strategy import blocked_ports
    known = game._known_routes(state)
    closed = set(blocked_ports(state))
    forbidden = route_network.denied(game, state, owner)
    active, conflicts = diplomacy.active_conflicts(state)
    unsafe = {key for _,key in active}
    if state.battle:
        unsafe.add(state.battle['target'])
        conflicts.add((state.battle['attacker'],state.battle['defender']))
    routes = [r for r in known if r['id'] not in forbidden and r['from'] not in unsafe and r['to'] not in unsafe
              and (r['from'], r['id']) not in closed and (r['to'], r['id']) not in closed]
    incoming = {}
    for origin, ends in game._directional_neighbors(routes, {}).items():
        for dest in ends:
            incoming.setdefault(dest, []).append(origin)
    return incoming, conflicts


def _suppliers(state, buyer, network):
    incoming, conflicts = network
    seen = {buyer.id}
    frontier = [buyer.id]
    for hops in range(1,LEGS+1):
        onward = []
        for end in frontier:
            for key in incoming.get(end, ()):
                if key in seen or key not in state.cities:
                    continue
                seen.add(key)
                seller = state.cities[key]
                if seller.owner == buyer.owner:
                    onward.append(key)
                    continue
                if (key not in ag.OX_DISTRICTS or seller.owner == 'neutral'
                        or (buyer.owner,seller.owner) in conflicts or (seller.owner,buyer.owner) in conflicts):
                    continue
                yield seller, hops
        frontier = onward


def demand(game, state, city):
    if (ag.mode(state) != ag.OXEN or city.owner == 'neutral' or not ag.uses_oxen(city.id)
            or ag.reformed(game,state,city.owner)):
        return 0
    project = state.extension[ag.FIELD]['projects'].get(city.id)
    level = min(3,project['level']+1) if project and project['kind'] in ag.CIVIL else 1
    need = ag.civil_teams(state,city,level)-ag.oxen(game,state,city)['total']
    if 'freight' in state.extension[ag.FIELD]:
        from . import cattle_freight as cf
        bought = state.extension[ag.FIELD].get('market',{}).get('bought',{}).get(city.id,0)
        need = min(need,cf.MAX_STOCK-bought)-cf.pending(state,city.id)
    return max(0,need)


def offers(game, state, city, *, automatic=False):
    shortage = demand(game,state,city)
    if not shortage or 'travel' not in state.extension:
        return []
    if 'freight' in state.extension[ag.FIELD]:
        from . import cattle_routes
        with ag.reading_duty(game,state):
            return cattle_routes.offers(game,state,city,shortage,automatic)
    batch = ag.batch_cache(game,state)
    key = ('cattle network',city.owner)
    if key not in batch:
        batch[key] = _network(game,state,city.owner)
    bids = []
    for seller, hops in _suppliers(state,city,batch[key]):
        owner = seller.owner
        if automatic and owner == state.player:
            continue
        score = diplomacy.effective_relation(state,city.owner,owner)
        trade = dynamic_diplomacy.remaining(state,'commerce',city.owner,owner)
        allied = diplomacy.allied(state, city.owner, owner)
        if score < diplomacy.NORMAL and not (trade or allied):
            continue
        rate = 12 if trade else 15 if allied or score >= diplomacy.friendly(state) else 18
        unit = rate + 2*(hops-1)
        stock = remaining(state,seller.id)
        limit = min(shortage,stock,diplomacy.gift_space(game,state,seller,'gold')//unit)
        if limit > 0:
            bids.append(dict(source=seller.id,seller=owner,stock=stock,limit=limit,unit=unit,hops=hops,
                             terms='commerce' if trade else 'friendly' if rate==15 else 'normal'))
    return sorted(bids,key=lambda b:(b['unit'],-b['limit'],b['source']))


def settle(game,state,city,quote,amount):
    cost = quote['unit']*amount
    seller = state.cities[quote['source']]
    if type(amount) is not int or not 1 <= amount <= quote['limit'] or cost > city.gold:
        raise GameError(STALE)
    command_books.spend(state,city,'strategy')
    ledger = state.extension[ag.FIELD].setdefault('market',dict(year=state.year,sold={},bought={}))
    for side, town in (('sold',seller),('bought',city)):
        ledger[side][town.id] = ledger[side].get(town.id,0)+amount
    city.gold -= cost
    seller.gold += cost
    dynamic_diplomacy.record_trade(state,city.owner,seller.owner)
    names = game.catalog.map_cities
    game._note(state, f"{names[seller.id]['name']} → {names[city.id]['name']}　耕牛 {amount} 屯 · 金 {cost}")


def execute(game, state, city, data):
    if 'freight' in state.extension.get(ag.FIELD,{}):
        from . import cattle_freight
        return cattle_freight.execute(game,state,city,data)
    if (set(data) != {'action','city','source','seller','amount','unit'} or type(data['amount']) is not int
            or type(data['unit']) is not int or not isinstance(data['source'],str)
            or not isinstance(data['seller'],str)):
        raise GameError(STALE)
    for bid in offers(game,state,city):
        if all(bid[k] == data[k] for k in ('source','seller','unit')):
            settle(game,state,city,bid,data['amount'])
            return
    raise GameError(STALE)


def procure(game,state,city,budget):
    """AI may fill a planned farm once, never spend its land order or protected funds."""
    if command_books.remaining(state, city.owner) < 2 or budget <= 0:
        return False
    need = demand(game,state,city)
    if need and need <= YEARLY:
        if 'freight' in state.extension[ag.FIELD]:
            from . import cattle_freight
            for bid in offers(game,state,city,automatic=True):
                if bid['total'] <= min(city.gold,budget):
                    cattle_freight.dispatch(game,state,city,bid)
                    break
            # In transit is never usable for this turn's cultivation.
            return False
        for bid in offers(game,state,city,automatic=True):
            if bid['limit'] >= need and need*bid['unit'] <= budget:
                settle(game,state,city,bid,need)
                return True
    return False
