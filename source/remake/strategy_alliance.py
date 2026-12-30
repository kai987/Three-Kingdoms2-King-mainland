"""Dated allied rendezvous using existing diplomacy, marching and AI guard budgets."""
from . import grain_rotation
from . import command_books, diplomacy, historical_campaigns, public_granary
from .errors import GameError
from .strategy import check, check_keys, hostile, report


def opportunities(game, state, routes, graph=None):
    owner = state.player
    friends = {c.owner for c in state.cities.values()} - {owner,'neutral'}
    friends = {f for f in friends if historical_campaigns.allied(state,owner,f)
               and diplomacy.effective_relation(state,owner,f)>=50}
    if not friends:
        return {}
    if graph is None:
        graph = game._directional_neighbors(routes,{})
    sources, partners, out = {}, {}, {}
    rivals = {c.owner for c in state.cities.values() if hostile(state,owner,c.owner)}
    for city in state.cities.values():
        if city.owner!=owner and city.owner not in friends:
            continue
        for key in graph.get(city.id,()):
            if key not in state.cities or state.cities[key].owner not in rivals:
                continue
            if city.owner==owner:
                sources.setdefault(key,[]).append(city.id)
            elif hostile(state,city.owner,state.cities[key].owner):
                partners.setdefault(key,[]).append(city.id)
    for target, homes in sources.items():
        if target in partners:
            for home in homes:
                out.setdefault(home,[]).extend([target,ally] for ally in partners[target])
    return out


def configure(game,state,home,pool,data):
    orders = pool.setdefault('pacts',{})
    owner = home.owner
    pact = orders.get(owner)
    if data['action']=='cancel':
        check_keys(data)
        check(pact and pact['home']==home.id)
        if pact['sent'] or pact['joined']:
            diplomacy._change_relation(state,owner,pact['ally'],-5)
        del orders[owner]
        return
    if data['action']=='postpone':
        check_keys(data)
        check(pact and pact['home']==home.id and not pact['sent'] and not pact['joined']
              and pact['due'] < pact['start']+12)
        pact['due'] += 1
        return
    check_keys(data,'target','base','actor','turns','grant')
    base, target, actor = data['base'], data['target'], data['actor']
    check(not pact and isinstance(base,str) and isinstance(target,str) and type(actor) is int
          and type(data['turns']) is int and 1<=data['turns']<=12
          and type(data['grant']) is int and 0<=data['grant']<=min(home.grain//4,5000))
    check([target,base] in opportunities(game,state,game._known_routes(state)).get(home.id,()))
    ally = state.cities[base].owner
    check(not any(r['ally'] in (owner,ally) or r['owner']==ally for r in orders.values()))
    check(game._personnel_actor(state,home,actor).troops)
    for origin in (home,state.cities[base]):
        quote = game._travel_path(state,origin.id,target,origin.owner,'fastest',adjacent=True)
        check(quote and quote['turns']<=data['turns'])
    command_books.spend(state,home,'strategy')
    orders[owner] = dict(owner=owner,home=home.id,base=base,target=target,enemy=state.cities[target].owner,
                         actor=actor,ally=ally,grant=data['grant'],start=state.turn,due=state.turn+data['turns'],
                         sent=0,joined=0)


def eligible(state,p):
    return (all(state.cities[p[seat]].owner==p[f] for seat,f in
                [('home','owner'),('base','ally'),('target','enemy')])
            and historical_campaigns.allied(state,p['owner'],p['ally'])
            and all(hostile(state,p[f],p['enemy']) for f in ('owner','ally')))


def advance(game,state,ai):
    """Once after opening the strategic queue, before autonomous departures."""
    pool = state.extension['strategy_council']
    orders = pool['pacts']
    for owner,p in sorted(list(orders.items())):
        home, base, target = [state.cities[p[k]] for k in ('home','base','target')]
        if not eligible(state,p) or state.player==p['ally']:
            report(state,pool,owner,home.id,'invalid')
            del orders[owner]
            continue
        if state.turn>=p['due']:
            if p['sent'] or p['joined']:
                diplomacy._change_relation(state,owner,p['ally'],-5)
            report(state,pool,owner,home.id,'lapsed')
            del orders[owner]
            continue
        try:
            left = p['due']-state.turn
            check(not any(key in state.extension['pending_succession'] for key in (owner,p['ally'])))
            # Assess both legs before committing either. Use the AI's legal
            # selection including flank defence, provisions and the ten slots.
            own = None
            if not p['sent']:
                check(game._personnel_actor(state,home,p['actor']).troops)
                own = game._travel_path(state,home.id,target.id,owner,'fastest',adjacent=True,officers=[p['actor']])
                check(own)
            if not p['joined']:
                check(ai.attack_slots(p['ally'])>0)
                option = ai.attack_option(base,target)
                check(option)
                ids = option['officers'][:game.catalog.rules.battle_officers_per_side-1]
                check(ids)
                if option['quote']['turns']>=left:
                    check(home.grain>=p['grant'] and public_granary.room(game,state,base)>=p['grant'])
                    ai.issue_attack(base,target,ids,option['mode'],None)
                    grain_rotation.move(state, home, base, p['grant'])
                    home.grain -= p['grant']
                    base.grain += p['grant']
                    p['joined'] = state.extension['travel']['counter']
                    report(state,pool,owner,base.id,'ally_sent',p['grant'])
            if own and own['turns']>=left:
                game._queue_march(state,home,target,[p['actor']],'attack',
                                  reserve_floor=0 if p['joined'] else p['grant'])
                p['sent'] = state.extension['travel']['counter']
            if p['sent'] and p['joined']:
                report(state,pool,owner,target.id,'joint',p['due'])
                del orders[owner]
        except GameError:
            report(state,pool,owner,home.id,'delayed',p['due'])


def validate(game,state,pool,valid):
    orders = pool.get('pacts',{})
    valid(isinstance(orders,dict))
    participants = set()
    for owner,p in orders.items():
        valid(isinstance(p,dict) and set(p)=={'owner','home','base','target','enemy','actor','ally','grant',
                                               'start','due','sent','joined'})
        valid(owner==p['owner'] and len({owner,p['ally'],p['enemy']})==3
              and all(p[k] in game.catalog.factions and p[k]!='neutral' for k in ('owner','ally','enemy'))
              and not participants.intersection((owner,p['ally']))
              and all(p[k] in state.cities for k in ('home','base','target'))
              and len({p['home'],p['base'],p['target']})==3
              and all(type(p[k]) is int for k in ('actor','grant','start','due','sent','joined'))
              and p['actor'] in state.officers and 0<=p['grant']<=5000 and 1<=p['start']<=state.turn
              and p['start']<p['due']<=p['start']+12 and not (p['sent'] and p['joined'])
              and all(0<=p[k]<=state.extension['travel']['counter'] for k in ('sent','joined')))
        participants.update((owner,p['ally']))
