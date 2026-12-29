"""Player-authorized district orders, one book at most per district and turn."""
from . import operations, fiscal, specialists, city_development, command_books, domestic, grain_units, logistics
from .errors import GameError
from .strategy import check, check_keys, hostile, report

POLICIES = ('guard', 'supply', 'farm', 'industry', 'attack')


def configure(game, state, home, pool, data):
    districts = pool.setdefault('districts', {})
    if data['action']=='disband':
        check_keys(data)
        check(home.id in districts and districts[home.id]['owner']==home.owner)
        del districts[home.id]
        operations.sync(state, pool)
        return
    check_keys(data, 'leader', 'members', 'policy', 'grain', 'reserve', 'objective')
    row = dict(owner=home.owner, **{k:v for k,v in data.items() if k not in ('city','action')})
    check(valid_row(state,home.id,row) and row['leader'] in home.roster.officer_ids
          and row['leader'] not in game._march_ids(state)
          and (operations.stage(state)<23 or operations.fit(state, home, row['leader'])))
    check(all(state.cities[k].owner==home.owner for k in row['members']))
    check(not any(set(d['members']).intersection(row['members']) for k,d in districts.items() if k!=home.id))
    if row['policy']=='attack':
        target = row['objective']
        check(hostile(state, home.owner, state.cities[target].owner) and target in game._neighbors(home.id,state))
    districts[home.id] = row
    operations.sync(state, pool)


def valid_row(state, seat, row):
    return (seat in state.cities and isinstance(row,dict) and set(row)=={
        'owner','leader','members','policy','grain','reserve','objective'}
        and operations.command_id(state, row['leader']) and row['leader'] in state.officers
        and type(row['members']) is list and 1 <= len(row['members']) <= len(state.cities)
        and all(isinstance(k,str) and k in state.cities for k in row['members'])
        and seat in row['members'] and len(set(row['members']))==len(row['members'])
        and row['policy'] in POLICIES and isinstance(row['owner'],str)
        and type(row['grain']) is int and 0<=row['grain']<=999999
        and type(row['reserve']) is int and 0<=row['reserve']<=99999
        and (row['objective'] in state.cities if row['policy']=='attack' else row['objective']==''))


def validate(game, state, pool, valid):
    jobs = pool.get('development',{})
    valid(isinstance(jobs,dict))
    for owner, job in jobs.items():
        valid(owner in state.extension['domestic']['factions'] and isinstance(job,dict)
              and set(job)=={'mode','last'} and job['mode'] in ('balanced','land','industry')
              and type(job['last']) is int and 0 <= job['last'] <= state.turn)
    rows = pool.get('districts', {})
    valid(isinstance(rows,dict))
    taken = set()
    for key,d in rows.items():
        valid(valid_row(state,key,d) and d['owner'] in game.catalog.factions and d['owner']!='neutral'
              and (operations.stage(state)<23 or d['leader'] in state.cities[key].roster.officer_ids)
              and not taken.intersection(d['members']))
        taken.update(d['members'])


def synchronize(state, pool):
    for seat,d in list(pool.get('districts',{}).items()):
        if state.cities[seat].owner!=d['owner'] or d['leader'] not in state.cities[seat].roster.officer_ids:
            report(state,pool,d['owner'],seat,'invalid')
            del pool['districts'][seat]
        else:
            d['members'] = [k for k in d['members'] if state.cities[k].owner==d['owner']]
    operations.sync(state, pool)


def recruit(game, state, city):
    r = game.catalog.data['rules']
    grain = grain_units.amount(r['recruit_grain_per_100'])
    gold_floor, grain_floor = 0, 0
    if operations.stage(state)>=24:
        policy = domestic.appointments(state,city.owner)['policy']
        gold_floor, grain_floor = fiscal.floors(state,city,policy['gold_floor'],policy['grain_floor'])
    check(city.gold >= gold_floor+r['recruit_gold_per_100'] and city.grain >= grain_floor+grain)
    command_books.spend(state, city, 'recruit')
    city.gold -= r['recruit_gold_per_100']
    city.grain -= grain
    domestic.add_reserves(game,state,city,r['recruit_per_action'],recruited=True)
    return r['recruit_per_action']


def send(game, state, source, target, absent, floor, surplus):
    ids = logistics._eligible(game,state,source,absent=absent)
    check(ids)
    escort = min(ids, key=lambda i:state.officers[i].troops)
    check(state.officers[escort].troops <= surplus)
    amount = min(1500, floor-target.grain, (source.grain-floor)//2)
    check(amount>0)
    logistics.dispatch(game,state,dict(source=source.id,target=target.id,officers=[escort],
                       cargo=dict(gold=0,grain=amount,reserves=0),route_mode='fastest'),source.owner,reserve_floor=floor)
    return amount


def advance(game, state, pool, *, human):
    """Human before end-turn delegation, AI seats when the strategic queue opens."""
    if not pool or not (pool.get('districts') or pool.get('development')):
        return
    synchronize(state,pool)
    develop(game,state,pool,human)
    if not pool.get('districts'):
        return
    for seat,d in sorted(pool['districts'].items()):
        owner = d['owner']
        if (owner==state.player)!=human or owner in state.extension['pending_succession']:
            continue
        if operations.stage(state)>=24:
            last = state.extension[operations.FIELD]['last']
            if last.get(seat,0)>=state.turn:
                continue
            last[seat] = state.turn
        try:
            # Each previous order can change officer availability and stocks.
            absent = game._march_ids(state)
            check(d['leader'] not in absent and command_books.can_spend(state,owner))
            cities = [state.cities[k] for k in d['members']]
            base = state.cities[seat]
            if operations.stage(state)>=23:
                check(operations.fit(state, base, d['leader']))
            if operations.stage(state)>=24 and d['policy'] in ('guard','farm','industry'):
                task = {'guard':'recruit','farm':'development','industry':'market'}[d['policy']]
                cities = [c for c in cities if operations.allowed(state,c,task)]
                check(cities)
            def strength(c):
                return c.reserves + sum(state.officers[i].troops for i in c.roster.officer_ids if i not in absent)
            policy = d['policy']
            if policy=='industry' and 'city_revenue' in state.extension:
                from . import city_revenue
                for city in sorted(cities,key=lambda c:(c.gold,c.id)):
                    amount = city_revenue.surplus(state,city)
                    if amount:
                        break
                else:
                    raise GameError('暫無可售餘貨。')
            elif policy=='guard':
                city = min(cities,key=strength)
                if strength(city)>=d['reserve']:
                    continue
                check(city.grain >= d['grain'] + grain_units.amount(game.catalog.data['rules']['recruit_grain_per_100']))
                amount = recruit(game,state,city)
            elif policy=='supply':
                city = min(cities,key=lambda c:c.grain)
                if city.grain>=d['grain']:
                    continue
                source = max(cities,key=lambda c:c.grain)
                check(strength(source) >= d['reserve'])
                amount = send(game,state,source,city,absent,d['grain'],strength(source)-d['reserve'])
            elif policy=='attack':
                city = state.cities[d['objective']]
                if city.owner==owner:
                    continue
                check(base.grain>d['grain'] and
                      hostile(state,owner,city.owner) and city.id in game._neighbors(seat,state))
                ids = [i for i in base.roster.officer_ids if i not in absent and i!=d['leader']
                       and state.officers[i].alive and state.officers[i].health and state.officers[i].troops]
                check(ids)
                actor = max(ids,key=lambda i:state.officers[i].troops)
                check(strength(base)-state.officers[actor].troops >= d['reserve'])
                game._personnel_actor(state,base,actor)
                game._queue_march(state,base,city,[actor],'attack',reserve_floor=d['grain'])
                amount = state.officers[actor].troops
            else:
                field = 'land' if policy=='farm' else 'industry'
                metrics = state.extension['city_development']['cities']
                city = min(cities,key=lambda c:metrics[c.id][field])
                ids = [i for i in city.roster.officer_ids if operations.command_id(state,i) and i not in absent
                       and domestic._working(state,owner,i)]
                check(ids)
                actor = max(ids,key=lambda i:city_development.development_skill(state.officers[i].profile,field))
                if operations.stage(state)>=24:
                    quote = city_development.quote(game,state,city.id,actor,'develop_'+field,owner,absent=absent)
                    post = domestic.appointments(state,owner)['policy']
                    gold, grain = fiscal.floors(state,city,post['gold_floor'],post['grain_floor'])
                    check(quote['eligible'] and city.gold-quote['gold_max']>=gold and city.grain>=grain)
                before = metrics[city.id][field]
                city_development.execute(game,state,dict(city=city.id,actor=actor,kind='develop_'+field),
                                         owner,batch_absent=absent)
                amount = metrics[city.id][field]-before
            report(state,pool,owner,city.id,policy,amount)
        except GameError:
            report(state,pool,owner,seat,'deferred')


def delegate(game, state, home, data):
    """One transaction. Separate the three switches from personal appointments."""
    from . import strategy
    bundle = operations.stage(state)>=24 and 'economy' in data
    check_keys(data, 'personnel','military','development','automatic', *(['economy'] if bundle else []))
    if bundle:
        check(type(data['economy']) is bool)
        realm = operations.layers(state, home)[0]
        operations.set_rights(state, home, 'realm', realm | dict.fromkeys(operations.ECONOMY, data['economy']))
    check(all(type(data[k]) is bool for k in ('personnel','military','automatic'))
          and data['development'] in ('off','balanced','land','industry')
          and 'city_development' in state.extension)
    owner = home.owner
    post = dict(faction=owner, policy=dict(auto_recruit=data['personnel'],
                recruit_enabled=data['military'], training_enabled=data['military']))
    if data['automatic']:
        post.update(civil='auto', military='auto')
    domestic.set_policy(game,state,post,owner)
    pool = state.extension.setdefault(strategy.KEY, strategy.new_pool())
    jobs = pool.setdefault('development',{})
    if data['development']=='off':
        jobs.pop(owner,None)
    else:
        jobs[owner] = dict(mode=data['development'], last=jobs.get(owner,{}).get('last',0))


def develop(game, state, pool, human):
    """At most one paid project per delegated realm at each strategy opening."""
    jobs = pool.get('development')
    if not jobs:
        return
    covered = {k for district in pool.get('districts',{}).values() for k in district['members']}
    metrics = state.extension['city_development']['cities']
    absent = game._march_ids(state)
    owned = {}
    for city in state.cities.values():
        if city.owner in jobs and city.id not in covered:
            owned.setdefault(city.owner,[]).append(city)
    for owner,job in sorted(jobs.items()):
        if ((owner == state.player) != human or owner in state.extension['pending_succession']
                or job['last'] >= state.turn):
            continue
        job['last'] = state.turn
        post = domestic.appointments(state,owner)
        if not command_books.can_spend(state,owner):
            continue
        fields = ('land','industry') if job['mode']=='balanced' else (job['mode'],)
        workers = domestic._available(state,owner,domestic._owned_ids(state,owner),absent)
        fields = [f for f in fields if specialists.assigned(post,'farm' if f=='land' else 'trade',workers) is not None]
        if 'city_revenue' in state.extension and 'industry' in fields:
            from . import city_revenue
            fields.remove('industry')
            sold = False
            for city in sorted(owned.get(owner,()),key=lambda c:(c.gold,c.id)):
                amount = city_revenue.surplus(state,city)
                if amount:
                    report(state,pool,owner,city.id,'industry',amount)
                    sold = True
                    break
            if sold:
                continue
        order = sorted((metrics[c.id][field],c.id,field) for c in owned.get(owner,()) for field in fields
                       if operations.allowed(state,c,'development'))
        for _,key,field in order:
            city = state.cities[key]
            ids = [i for i in city.roster.officer_ids if i not in absent and domestic._working(state,owner,i)]
            if not ids:
                continue
            actor = max(ids,key=lambda i:city_development.development_skill(state.officers[i].profile,field))
            kind = 'develop_'+field
            quote = city_development.quote(game,state,key,actor,kind,owner,absent=absent)
            gold, grain = post['policy']['gold_floor'], 0
            if operations.stage(state)>=24:
                gold, grain = fiscal.floors(state,city,gold,post['policy']['grain_floor'])
            if not quote['eligible'] or city.gold - quote['gold_max'] < gold or city.grain < grain:
                continue
            before = metrics[key][field]
            city_development.execute(game,state,dict(city=key,actor=actor,kind=kind),owner,batch_absent=absent)
            report(state,pool,owner,key,'farm' if field=='land' else 'industry',metrics[key][field]-before)
            break
