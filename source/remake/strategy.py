"""Optional council orders. Persistent data starts with the first accepted order."""
from . import grain_rotation
from . import operations, battle_command, naval_battle, battle_survey, command_books, historical_campaigns, public_granary
from .errors import GameError

KEY = 'strategy_council'
# build cost, fighting strength, grain capacity, upkeep, permitted water
HULLS = {
    'scout': (60, 3, 200, 12, 'river'),
    'ram': (100, 6, 250, 20, 'river'),
    'fighter': (145, 8, 400, 28, 'both'),
    'tower': (220, 12, 500, 46, 'river'),
    'barge': (95, 2, 2200, 16, 'both'),
    'ocean': (180, 9, 1500, 32, 'sea'),
}
MISSIONS = ('escort', 'patrol', 'blockade')
REPORTS = {'maoniu','post_empty','cleared','upkeep','restored_water','neglected','public_complete','loaded','quay','lost_cargo','unloaded','waiting','closed','sold','purchased_land','purchased_industry','migrate','hold','restore','failed','delayed','ally_sent','joint','lapsed','guard','supply','farm','industry','attack','deferred','invalid', 'sent', 'victory', 'defeat', 'blockade', 'patrol', 'sunk', 'unpaid', 'returned'}


def check(condition):
    if not condition:
        raise GameError('操作参数无效。')


def new_pool():
    return dict(version=1, settled=0, fleets={}, reports=[])


def report(state, pool, owner, city, kind, amount=0):
    pool['reports'].append(dict(turn=state.turn, owner=owner, city=city, kind=kind, amount=amount))
    del pool['reports'][:-60]


def lanes(game, state, routes=None):
    return {r['id']: r for r in (game._known_routes(state) if routes is None else routes)
            if r['mode'] in ('sea', 'river') and r['from'] in state.cities and r['to'] in state.cities}


def other(route, home):
    if route and home == route['from']:
        return route['to']
    if route and home == route['to'] and not route.get('one_way'):
        return route['from']
    return None


def hostile(state, owner, enemy):
    return enemy not in ('neutral', owner) and not historical_campaigns.attack_blocked(state, owner, enemy)


def view(game, state, routes, graph, *, marching=None):
    if not state or state.phase != 'city' or state.player == 'observer':
        return {}
    from . import strategy_alliance, strategy_history, strategy_economy, public_works
    ports = {}
    for key, route in lanes(game, state, routes).items():
        for home in (route['from'], route['to']):
            if state.cities[home].owner != state.player:
                continue
            target = other(route, home)
            if target is None:
                continue
            owner = state.cities[target].owner
            ports.setdefault(home, []).append(dict(id=key, target=target, mode=route['mode'],
                                                  hostile=hostile(state, state.player, owner),
                                                  **({'turns':max(1,(route['days']+9)//10)} if operations.stage(state) else {}),
                                                  **({'weather':naval_battle.conditions(state,route,home,target)}
                                                     if battle_survey.enabled(state) else {})))
    from . import households, specialists, cattle_freight, industry
    freight = cattle_freight.view(game,state)
    from . import road_stations
    return dict(**road_stations.view(game,state),industry=industry.view(game,state,state.extension.get(KEY,{}),ports,marching=marching),specialists=specialists.view(game,state,marching=marching),freight=freight,**({'families': households.view(game,state)} if households.FIELD in state.extension else {}),
                construction=public_works.view(game, state), ports=ports, hulls={k:list(v) for k,v in HULLS.items()},
                joint=strategy_alliance.opportunities(game,state,routes,graph),
                economy=strategy_economy.view(game,state,routes,graph), **strategy_history.overview(game,state))


def check_keys(payload, *keys):
    check(set(payload) == {'action', 'city', *keys})


def _new_fleet(state, owner, captain, hull):
    ship = dict(owner=owner, captain=captain, hull=hull, hp=100, blocked=False,
                mission='', route='', target='', enemy='', remaining=0)
    if battle_survey.enabled(state):
        ship.update(formation='line', order='volley')
    if operations.stage(state):
        ship.update(cargo=0, provisions=0, paid_turn=0)
    return ship


def fleet_order(game, state, home, pool, data):
    action = data['action']
    ships = pool['fleets']
    f = ships.get(home.id)
    modern=battle_survey.enabled(state)
    if action=='maneuver':
        check_keys(data,'order','formation')
        check(modern and f and f['owner']==home.owner and f['mission']
              and data['order'] in naval_battle.ORDERS and data['formation'] in naval_battle.FORMATIONS)
        f.update(order=data['order'],formation=data['formation'])
        return
    if action == 'stand_down':
        check_keys(data)
        check(f and f['owner'] == home.owner)
        if f['mission']:
            f.update(blocked=False, mission='', route='', target='', enemy='', remaining=0)
        else:
            del ships[home.id]
        return
    routes = lanes(game, state)
    if action == 'build':
        check_keys(data, 'hull', 'captain')
        ident, hull = data['captain'], data['hull']
        check(not f and type(ident) is int and ident in home.roster.officer_ids
              and ident not in game._march_ids(state) and state.officers[ident].alive
              and isinstance(hull, str) and hull in HULLS)
        cost, _, _, _, mode = HULLS[hull]
        check(home.gold >= cost and any(other(r, home.id) and mode in (r['mode'], 'both') for r in routes.values()))
        command_books.spend(state, home, 'strategy')
        home.gold -= cost
        ships[home.id] = _new_fleet(state, home.owner, ident, hull)
        return
    if modern and 'formation' in data:
        check_keys(data,'route','mission','order','formation')
        check(data['order'] in naval_battle.ORDERS and data['formation'] in naval_battle.FORMATIONS)
    else:
        check_keys(data, 'route', 'mission')
    check(f and f['owner'] == home.owner and not f['mission'] and isinstance(data['route'], str))
    route, task = routes.get(data['route']), data['mission']
    target = other(route, home.id)
    check(target and task in MISSIONS and HULLS[f['hull']][4] in ('both', route['mode']))
    owner = state.cities[target].owner
    check(task == 'patrol' or (task == 'escort' and owner == home.owner)
          or (task == 'blockade' and hostile(state, home.owner, owner)))
    check(f['captain'] in home.roster.officer_ids and f['captain'] not in game._march_ids(state))
    command_books.spend(state, home, 'strategy')
    if modern:
        f.update(formation=data.get('formation','line'),order=data.get('order','volley'))
    f.update(route=route['id'], target=target, blocked=False, mission=task, enemy=owner,
             remaining=max(1, (route['days'] + 9)//10))


def execute(game, state, data):
    home = game._owned_city(state, data.get('city'))
    if data.get('action') in ('bond_enable','bond_action'):
        from . import officer_bonds
        if data['action']=='bond_enable':
            check_keys(data)
            return officer_bonds.enable(game,state)
        return officer_bonds.order(game,state,home,data)
    if data.get('action') in ('family_enable','marry','family_change'):
        from . import households
        return households.order(game,state,home,data)
    if data.get('action') in ('levy','accept_tax_debt','repair_district','cancel_repair','census','edict'):
        from . import taxation
        return taxation.order(game,state,home,data)
    if data.get('action') == 'repair_water':
        from . import irrigation
        return irrigation.order(state, home, data)
    if data.get('action') == 'public_work':
        from . import public_works
        return public_works.order(game, state, home, data)
    if data.get('action') == 'specialists':
        from . import specialists
        return specialists.order(game,state,home,data)
    if data.get('action') == 'authority':
        check_keys(data, 'scope', 'rights')
        return operations.set_rights(state, home, data['scope'], data['rights'])
    if data.get('action') == 'delegate':
        from . import strategy_districts
        return strategy_districts.delegate(game,state,home,data)
    if data.get('action') == 'open_market':
        from . import cattle_freight
        return cattle_freight.open_market(game,state,home,data)
    if data.get('action') in ('return_cattle','extend_cattle'):
        from . import cattle_freight
        return cattle_freight.respond(game,state,home,data)
    if data.get('action') == 'enable_freight':
        from . import cattle_freight
        check_keys(data)
        return cattle_freight.enable(state)
    if data.get('action') == 'buy_oxen':
        from . import cattle_market
        return cattle_market.execute(game,state,home,data)
    pool = state.extension.setdefault(KEY, new_pool())
    action = data.get('action')
    if action=='road_post':
        from . import road_stations
        check_keys(data,'post','operation')
        return road_stations.order(game,state,home,pool,data['post'],data['operation'])
    if action=='industry':
        from . import industry
        return industry.order(game,state,home,pool,data)
    stage = pool.get('industry',{}).get('stage',0)
    if stage>=4 and action in ('workshop','trade','close_trade') or stage>=5 and action in ('build','sail','stand_down','maneuver'):
        raise GameError('已啟用實物生產，請使用新工坊或船場。')
    if action in ('workshop','trade','close_trade','migrate'):
        from . import strategy_economy
        return strategy_economy.order(game,state,home,pool,data)
    if action in ('follow','recommend','intercede'):
        from . import strategy_history
        return strategy_history.order(game,state,home,pool,data)
    if action in ('agree','postpone','cancel'):
        from . import strategy_alliance
        return strategy_alliance.configure(game,state,home,pool,data)
    if action in ('district','disband'):
        from . import strategy_districts
        return strategy_districts.configure(game,state,home,pool,data)
    if action in ('build', 'sail', 'stand_down','maneuver'):
        return fleet_order(game, state, home, pool, data)
    check(False)


def fleet_strength(state, f):
    captain = state.officers[f['captain']]
    return HULLS[f['hull']][1] * f['hp']//100 + captain.profile.intellect//25


def navy(game, state, pool, routes=None):
    ships = pool['fleets']
    if not ships and not state.extension.get(operations.FIELD, {}).get('quay'):
        return
    if pool.get('industry',{}).get('stage',0)>=5:
        from . import shipyards
        return shipyards.navy(game,state,pool,routes)
    routes, absent = lanes(game, state, routes), game._march_ids(state)
    supporting = {(r['owner'], r['target']) for r in state.extension['travel']['marches']
                  if r['kind']=='attack' and r['status']!='returning'}
    ready = {}
    for key, f in sorted(list(ships.items())):
        city = state.cities[key]
        f['blocked'] = False
        if city.owner != f['owner'] or f['captain'] not in city.roster.officer_ids:
            report(state, pool, f['owner'], key, 'invalid')
            del ships[key]
            continue
        if not f['mission']:
            continue
        route = routes.get(f['route'])
        target = state.cities[f['target']]
        if (f['captain'] in absent or other(route, key) != target.id or f['enemy'] != target.owner
                or (f['mission']=='blockade' and not hostile(state, city.owner, target.owner))):
            f.update(blocked=False, mission='', route='', target='', enemy='', remaining=0)
            report(state, pool, city.owner, key, 'returned')
            continue
        cost = HULLS[f['hull']][3]
        if city.grain < cost:
            report(state, pool, city.owner, key, 'unpaid')
            continue
        city.grain -= cost
        f['remaining'] = max(0, f['remaining'] - 1)
        if not f['remaining']:
            ready[key] = f
    # Resolve opposing fleets once per reach. Ports without ships can mobilise
    # shore defences from their actual garrison. No campaign RNG is consumed.
    fought = set()
    for key, f in ready.items():
        if f['mission'] != 'blockade' or key in fought:
            continue
        target = state.cities[f['target']]
        guard = ready.get(target.id)
        if guard and guard['route'] != f['route']:
            guard = None
        strength = fleet_strength(state, f) + 2*int((f['owner'], target.id) in supporting)
        defence = (fleet_strength(state, guard) if guard else
                   min(9, 2 + sum(state.officers[i].troops for i in target.roster.officer_ids if i not in absent)//1800))
        if battle_survey.enabled(state):
            won=naval_battle.resolve(state,pool,routes[f['route']],key,f,guard,strength,defence,
                                     (f['owner'],target.id) in supporting)
        else:
            won = battle_command.wins_at_sea(state, f, guard, strength, defence)
            f['hp'] -= 10 if won else 35
            if guard:guard['hp'] -= 35 if won else 10
        if guard:
            fought.add(target.id)
            report(state, pool, guard['owner'], target.id, 'defeat' if won else 'victory')
        if won:
            f['blocked'] = True
            loss = min(target.grain//10, strength*35)
            target.grain -= loss
            report(state, pool, f['owner'], key, 'victory', loss)
            report(state, pool, target.owner, target.id, 'blockade', loss)
        else:
            report(state, pool, f['owner'], key, 'defeat')
        fought.add(key)
    for key, f in ready.items():
        city = state.cities[key]
        if f['hp'] <= 0:
            report(state, pool, f['owner'], key, 'sunk')
            del ships[key]
        elif f['mission']=='escort':
            target = state.cities[f['target']]
            amount = min(HULLS[f['hull']][2], city.grain//4, public_granary.room(game, state, target))
            grain_rotation.move(state, city, target, amount)
            city.grain -= amount
            target.grain += amount
            report(state, pool, city.owner, key, 'sent', amount)
            f.update(blocked=False, mission='', route='', target='', enemy='', remaining=0)
        elif f['mission']=='patrol' and key not in fought:
            report(state, pool, city.owner, key, 'patrol')


def settle(game, state):
    """One shared commit before the ten-day calendar advances, never on reads."""
    pool = state.extension.get(KEY)
    if not pool or pool['settled'] >= state.turn:
        return
    pool['settled'] = state.turn
    if 'road_posts' in pool:
        from . import road_stations
        road_stations.advance(game,state,pool)
    # Only physical legs are shared. A battle can change trade permissions immediately.
    routes = game._known_routes(state) if pool['fleets'] or (pool.get('works') and state.day==21) else None
    navy(game, state, pool, routes)
    from . import strategy_history
    strategy_history.advance(game,state,pool)
    from . import public_works
    assignments = public_works.shifts(state, pool)
    from . import strategy_economy
    if 'industry' in pool:
        from . import industry
        industry.tick(game,state,pool,routes)
    if pool.get('industry',{}).get('stage',0)<4:
        strategy_economy.month(game,state,pool,routes)
    public_works.advance(game, state, pool, assignments)


def validate(game, state):
    pool = state.extension[KEY]
    def valid(test):
        if not test:
            raise ValueError('Invalid strategy council')
    modern=battle_survey.enabled(state)
    valid(isinstance(pool,dict))
    if 'road_posts' in pool or game.catalog.data.get('historic_roads'):
        from . import road_stations
        road_stations.validate(game,state,pool,valid)
    if modern:naval_battle.validate(game,state,pool,valid)
    valid(isinstance(pool, dict) and set(pool)-({'water_battles'} if modern else set())-{'road_posts','districts','pacts','tasks','works','development','industry','public_works','reclamation'} == set(new_pool()) and type(pool['version']) is int and pool['version']==1)
    valid(type(pool['settled']) is int and 0 <= pool['settled'] <= state.turn)
    valid(isinstance(pool['reports'], list) and len(pool['reports']) <= 60)
    for r in pool['reports']:
        valid(isinstance(r, dict) and set(r)=={'turn','owner','city','kind','amount'}
              and r['city'] in state.cities and r['owner'] in game.catalog.factions and r['kind'] in REPORTS
              and type(r['amount']) is int and 0 <= r['amount'] <= 999999999
              and type(r['turn']) is int and 1 <= r['turn'] <= state.turn)
    from . import strategy_districts
    strategy_districts.validate(game,state,pool,valid)
    from . import strategy_alliance
    strategy_alliance.validate(game,state,pool,valid)
    from . import strategy_history
    strategy_history.validate(state,pool,valid)
    from . import public_works
    public_works.validate(game, state, pool, valid)
    from . import strategy_economy
    strategy_economy.validate(game,state,pool,valid)
    valid(isinstance(pool['fleets'], dict))
    if 'industry' in pool:
        from . import industry
        industry.validate(game,state,pool,valid)
        if pool['industry']['stage']>=5:
            return
    for key, f in pool['fleets'].items():
        valid(key in state.cities and isinstance(f,dict))
        if modern:valid(f.get('order') in naval_battle.ORDERS and f.get('formation') in naval_battle.FORMATIONS)
        valid(set(f)-(naval_battle.FIELDS if modern else set())=={
            'owner','captain','hull','hp','mission','route','target','enemy','remaining','blocked'})
        valid(f['owner'] in game.catalog.factions and f['owner']!='neutral'
              and type(f['captain']) is int and f['captain'] in state.officers and f['hull'] in HULLS
              and type(f['hp']) is int and 1<=f['hp']<=100
              and type(f['remaining']) is int and 0<=f['remaining']<=500)
        valid(type(f['blocked']) is bool and (not f['blocked'] or f['mission']=='blockade'))
        if f['mission']:
            valid(f['mission'] in MISSIONS and f['target'] in state.cities and f['target']!=key
                  and isinstance(f['route'],str) and f['enemy'] in game.catalog.factions
                  and (f['mission']!='escort' or f['enemy']==f['owner']))
        else:
            valid(f['mission']==f['route']==f['target']==f['enemy']=='' and not f['remaining'])


def blocked_ports(state, owner=None):
    for key, f in state.extension.get(KEY, {}).get('fleets', {}).items():
        if not f['blocked'] or owner is not None and f['enemy'] != owner:
            continue
        key=f.get('base',key)
        if (state.cities[key].owner == f['owner'] and state.cities[f['target']].owner == f['enemy']
                and hostile(state, f['owner'], f['enemy'])):
            yield f['target'], f['route']


def closures(state, owner):
    """Only the defeated port owner loses access, until recall or the next fight."""
    return frozenset(route for _, route in blocked_ports(state, owner))


def plan(game, state):
    """AI queue opening only. Defend a threatened harbour with one affordable ship."""
    pool = state.extension.get(KEY)
    if not pool:
        return
    from . import strategy_districts
    strategy_districts.advance(game,state,pool,human=False)
    if 'road_posts' in pool:
        from . import road_stations
        road_stations.defend(game,state,pool)
    stage=pool.get('industry',{}).get('stage',0)
    if stage>=5:
        from . import shipyards
        shipyards.defend(game,state,pool)
        if 'food' in state.extension:
            from . import food_trade
            food_trade.manage(game,state)
        return
    ships = pool['fleets']
    attacks = [f for f in ships.values() if f['mission']=='blockade']
    if not attacks:
        return
    routes, busy = lanes(game, state), game._march_ids(state)
    for attack in attacks:
        city = state.cities[attack['target']]
        route = routes.get(attack['route'])
        opponent = other(route, city.id)
        if (city.owner in (state.player, 'neutral') or city.owner!=attack['enemy'] or not opponent
                or state.cities[opponent].owner!=attack['owner'] or not hostile(state,city.owner,attack['owner'])
                or city.id in ships or city.gold < 350 or city.grain < 1000
                or not command_books.can_spend(state,city.owner,2)):
            continue
        ids = [i for i in city.roster.officer_ids if type(i) is int and i not in busy and state.officers[i].alive]
        if not ids:
            continue
        captain = max(ids, key=lambda i: state.officers[i].profile.intellect)
        command_books.spend(state, city, 'strategy')
        command_books.spend(state, city, 'strategy')
        city.gold -= HULLS['fighter'][0]
        guard = _new_fleet(state, city.owner, captain, 'fighter')
        guard.update(mission='patrol', route=route['id'], target=opponent,
                     enemy=attack['owner'], remaining=1)
        if battle_survey.enabled(state):
            weather = naval_battle.conditions(state, route, city.id, opponent)
            if weather['wind'] > 0 and not weather['storm'] and attack['formation'] == 'linked':
                guard['order'] = 'fire'
            elif weather['flow'] > 0 or weather['wind'] < 0:
                guard.update(formation='wedge', order='board')
        ships[city.id] = guard
