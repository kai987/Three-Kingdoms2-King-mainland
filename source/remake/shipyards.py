"""Ships in store are uncrewed. Active fleets have stable IDs independent of port."""
from . import grain_rotation
from collections import defaultdict
from math import ceil

from . import (agriculture, grain_delivery, operations, strategic_granary, battle_command, battle_survey, command_books, industry as ind,
               naval_battle, public_granary, workforce, strategy as st)
from .industry import require, natural, change, stock, note

TIERS = dict(scout=1,barge=1,ram=2,fighter=2,tower=3,ocean=3)
DAYS = dict(scout=20,barge=30,ram=40,fighter=50,tower=70,ocean=60)
CREW = 20


def migrate(state,council,p):
    for k,f in council['fleets'].items():
        f.update(base=k,crew=0,sealed=False)
        r=p['towns'].get(k)
        if r:
            r['yard']=max(r['yard'],TIERS[f['hull']])


def berthed(council,city):
    return [f for f in council['fleets'].values() if f['base']==city or
            f['mission']=='rebase' and f['target']==city]


def invalidate(game, state):
    memo = agriculture.batch_cache(game, state)
    for key in ('patrols', 'delivery_dates', grain_delivery.FIELD):
        memo.pop(key, None)


def offload(game, state, council, key, n, seats=None):
    city = state.cities[key]
    amount = min(n, public_granary.room(game, state, city, seats))
    if amount:
        grain_rotation.unload(state, 'quay:'+key, city, amount)
        city.grain += amount
        st.report(state, council, city.owner, key, 'unloaded', amount)
    return n - amount


def recall(state, council, f, game=None, seats=None):
    """Unspent stores return to the base. A full warehouse leaves a physical quay balance."""
    if 'cargo' in f:
        n = f['cargo'] + f['provisions']
        key = f['base']
        if n and grain_rotation.ledger(state):
            grain_rotation.pack(state, 'quay:'+key, grain_rotation.unpack(
                state, grain_rotation.fleet_id(council, f), n, remaining=n, close=True))
        if game:
            invalidate(game, state)
            if n:
                n = offload(game, state, council, key, n, seats)
        if n:
            quay = state.extension[operations.FIELD]['quay']
            quay[key] = quay.get(key, 0) + n
            st.report(state, council, f['owner'], key, 'quay', n)
    reset(f)


def lost(state, council, f):
    amount = f.get('cargo', 0) + f.get('provisions', 0)
    if amount:
        st.report(state, council, f['owner'], f['base'], 'lost_cargo', amount)


def reset(f):
    if 'cargo' in f:
        f.update(cargo=0, provisions=0, paid_turn=0)
    f.update(blocked=False,mission='',route='',target='',enemy='',remaining=0)


def reconcile(state,council,p):
    ships = council['fleets']
    for ref,f in list(ships.items()):
        city = state.cities[f['base']]
        if city.owner!=f['owner']:
            lost(state, council, f)
            state.soldiers['lost']+=f['crew']
            ind.count(p,'losses',f['hull'],1)
            del ships[ref]
        elif f['captain'] not in city.roster.officer_ids:
            f['captain']=None
            recall(state, council, f)
        elif operations.stage(state) and f['mission'] and (
                not operations.fit(state, city, f['captain']) or
                state.cities[f['target']].owner != f['enemy']):
            recall(state, council, f)


def plans(state,p,key,waters,holds):
    r = p['towns'][key]
    skilled = ind.region(key)[3]
    tasks = sum(w['good'] in TIERS for w in r['works'])
    result = {}
    for hull,tier in TIERS.items():
        cost,_,_,_,mode = st.HULLS[hull]
        if not waters or mode!='both' and mode not in waters:
            continue
        days = DAYS[hull]
        required = dict(timber=tier,rope=1)
        if tier>1:
            required['iron']=1
        inputs = {g:min(n,stock(r,g)) for g,n in required.items() if stock(r,g)}
        price = cost-sum(ind.COST.get(g,5)*n for g,n in inputs.items())
        result[hull] = dict(tier=tier,days=days*4//5 if skilled else days,price=price,inputs=inputs,
            eligible=tier<=max(1,r['yard']) and tasks<1+int(r['yard']==3) and
                     ind.room(p,key,hull,holds)>0)
    return result


def construct(state,p,city,hull,plan,batch=None):
    require(plan and plan['eligible'],'船場等級、工位或港庫不足。')
    r = p['towns'][city.id]
    workforce.require(state, p, city.id, workforce.workshop(hull)[1], batch)
    ind.pay(state,city,r,plan['price'])
    for g,n in plan['inputs'].items():
        change(r,g,-n)
    r['works'].append(dict(good=hull,left=plan['days'],inputs=plan['inputs']))


def captain(state,city,ships,key,absent):
    require(operations.fit(state,city,key) and key not in absent and
            all(f['captain']!=key for f in ships.values()),'主將須在城且未兼領其他船隊。')


def commission(state,council,p,city,hull,actor,absent,batch=None):
    r = p['towns'][city.id]
    ships = council['fleets']
    require(len(berthed(council,city.id))<max(1,r['yard']) and stock(r,hull)>0 and city.reserves>=CREW,
            '需要待編船、空泊位及預備兵 20。')
    workforce.require_crew(state, p, city.id, CREW, batch)
    captain(state,city,ships,actor,absent)
    command_books.spend(state,city,'strategy')
    city.reserves-=CREW
    change(r,hull,-1)
    f=st._new_fleet(state,city.owner,actor,hull)
    f.update(base=city.id,sealed=False,crew=CREW)
    ships['fleet-'+str(p['serial'])]=f
    p['serial']+=1


def execute(game,state,council,p,city,data):
    ships = council['fleets']
    key,r = city.id,p['towns'][city.id]
    task = data.get('task')
    require(type(task) is str)
    def fields(*names):
        st.check_keys(data,'op','task',*names)
    routes = st.lanes(game,state)
    waters = {v['mode'] for v in routes.values() if st.other(v,key)}
    if task=='yard':
        fields()
        require(waters and r['yard']<3)
        ind.pay(state,city,r,(1+r['yard'])*150)
        r['yard']+=1
        return
    if task in ('build','commission'):
        fields('hull',*(['actor'] if task=='commission' else []))
        hull = data['hull']
        available = plans(state,p,key,waters,ind.incoming(p))
        require(type(hull) is str and hull in available)
        if task=='build':
            construct(state,p,city,hull,available[hull])
        else:
            commission(state,council,p,city,hull,data['actor'],game._march_ids(state))
        return
    ref = data.get('fleet')
    require(type(ref) is str and ref in ships and ships[ref]['base']==key)
    f = ships[ref]
    require(f['owner']==city.owner)
    if task=='return':
        fields('fleet')
        require(f['mission'])
        recall(state,council,f,game)
        return
    if task=='tactics':
        fields('fleet','order','formation')
        require(f['mission'] and battle_survey.enabled(state) and
                data['order'] in naval_battle.ORDERS and data['formation'] in naval_battle.FORMATIONS)
        f.update(order=data['order'],formation=data['formation'])
        return
    require(not f['mission'],'船隊出勤中，請先撤回。')
    hull = f['hull']
    if task=='captain':
        fields('fleet','actor')
        captain(state,city,ships,data['actor'],game._march_ids(state))
        require(city.reserves>=CREW-f['crew'])
        workforce.require_crew(state, p, key, CREW-f['crew'])
        command_books.spend(state,city,'strategy')
        city.reserves-=CREW-f['crew']
        f.update(captain=data['actor'],crew=CREW)
    elif task=='sail':
        physical = operations.stage(state) >= 22
        escort = physical and data.get('mission') == 'escort'
        fields('fleet','route','mission', *([k for k in ('amount','shipment') if k in data] if escort else []))
        route = routes.get(data['route']) if type(data['route']) is str else None
        dest = st.other(route,key)
        mission = data['mission']
        require(p['stage'] < 8 or f['crew'] == CREW, '請先任命主將並補足水手。')
        require(dest and mission in (*st.MISSIONS,'rebase') and not f['sealed']
                and st.HULLS[hull][4] in ('both',route['mode']) and f['captain'] is not None and
                f['captain'] not in game._march_ids(state))
        enemy = state.cities[dest].owner
        if mission=='rebase':
            require(len(berthed(council,dest))<max(1,p['towns'][dest]['yard']))
        require(mission=='patrol' or mission in ('escort','rebase') and enemy==city.owner or
                mission=='blockade' and st.hostile(state,city.owner,enemy))
        turns = max(1,ceil(route['days']/10))
        if physical:
            require(operations.fit(state, city, f['captain']), '主將無法出勤。')
            invalidate(game, state)
        if escort:
            ledger = grain_delivery.snapshot(game, state, p)
            provisions = turns * st.HULLS[hull][3]
            if 'shipment' in data:
                quote = data['shipment']
                require('amount' in data and isinstance(quote,dict) and natural(quote.get('provisions'))
                        and quote==dict(target=dest,provisions=provisions), '航程或船糧已變，請重新確認。')
            maximum = min(st.HULLS[hull][2], ledger(city)['free'] - provisions,
                          ledger(state.cities[dest])['room'])
            amount = data.get('amount', maximum)
            require(natural(amount, 1, maximum), '裝糧不足、超載或目的地倉位不足。')
        command_books.spend(state,city,'strategy')
        if escort:
            if grain_rotation.ledger(state):
                grain_rotation.load(state, grain_rotation.fleet_id(council, f), city, amount+provisions)
            city.grain -= amount + provisions
            f.update(cargo=amount, provisions=provisions)
            st.report(state, council, city.owner, key, 'loaded', amount)
            invalidate(game, state)
        f.update(mission=mission,route=route['id'],target=dest,enemy=enemy,remaining=turns)
    else:
        fields('fleet')
        if task=='seal':
            f['sealed']=not f['sealed']
        elif task=='repair':
            require(f['hp']<100)
            ind.pay(state,city,r,ceil((100-f['hp'])*st.HULLS[hull][0]/200))
            f['hp']=100
        else:
            require(task in ('scrap','store'))
            if task=='store':
                require(f['hp']==100 and ind.room(p,key,hull)>0,'請先修復船體或騰出港庫。')
                change(r,hull,1)
            else:
                n=min(ind.room(p,key,'timber'),TIERS[hull]*f['hp']//100)
                if n:
                    change(r,'timber',n)
                    ind.count(r,'produced','timber',n)
                ind.count(r,'consumed',hull,1)
            city.reserves+=f['crew']
            del ships[ref]


def defend(game,state,council):
    ships=council['fleets']
    threats=[f for f in ships.values() if f['mission']=='blockade']
    if not threats:
        return
    stationed=defaultdict(list)
    for f in ships.values():
        if not f['sealed'] and not f['mission'] and f['captain'] is not None:
            stationed[f['base']].append(f)
    routes=st.lanes(game,state)
    busy=game._march_ids(state)
    for enemy in threats:
        city=state.cities[enemy['target']]
        route=routes.get(enemy['route'])
        if (city.owner in ('neutral',state.player) or city.owner!=enemy['enemy']
                or st.other(route,city.id)!=enemy['base'] or city.grain<1000
                or not command_books.can_spend(state,city.owner)):
            continue
        guard=max((f for f in stationed[city.id] if not f['mission'] and f['captain'] not in busy
                   and (not operations.stage(state) or (f['crew']==CREW and operations.fit(state,city,f['captain'])
                        and strategic_granary.available(state,city)>=st.HULLS[f['hull']][3]))
                   and f['owner']==city.owner and st.HULLS[f['hull']][4] in ('both',route['mode'])),
                  key=lambda f:st.fleet_strength(state,f),default=None)
        if guard:
            command_books.spend(state,city,'strategy')
            guard.update(mission='patrol',route=route['id'],target=enemy['base'],enemy=enemy['owner'],
                         remaining=max(1,ceil(route['days']/10)))


def engagement(state,council,route,attackers,guards,support,absent):
    """One naval contact per physical lane. Share damage across each side."""
    f=attackers[0]
    guard=guards[0] if guards else None
    key=f['base']
    target=state.cities[f['target']]
    aided=(f['owner'],target.id) in support
    power=sum(st.fleet_strength(state,s) for s in attackers)+2*int(aided)
    defence=(sum(st.fleet_strength(state,s) for s in guards) if guards else
             min(9,2+sum(state.officers[i].troops for i in target.roster.officer_ids if i not in absent)//1800))
    if battle_survey.enabled(state):
        a,b=f.copy(),guard.copy() if guard else None
        won=naval_battle.resolve(state,council,route,key,a,b,power,defence,aided)
        taken,dealt=f['hp']-a['hp'],guard['hp']-b['hp'] if guard else 0
    else:
        won=battle_command.wins_at_sea(state,f,guard,power,defence)
        taken,dealt=(10,35) if won else (35,10)
    for group,harm in ((attackers,taken),(guards,dealt)):
        for index,ship in enumerate(group):
            ship['hp']-=harm//len(group)+int(index<harm%len(group))
            st.report(state,council,ship['owner'],ship['base'],'victory' if (group is attackers)==won else 'defeat')
    if won:
        for ship in attackers:
            ship['blocked']=ship['hp']>0
        loss=min(target.grain//10,power*35)
        target.grain-=loss
        st.report(state,council,target.owner,target.id,'blockade',loss)


def deliver(state, game, council, f, seats):
    target = state.cities[f['target']]
    amount = min(f['cargo'], public_granary.room(game, state, target, seats))
    if amount:
        if grain_rotation.ledger(state):
            grain_rotation.unload(state, grain_rotation.fleet_id(council, f), target, amount,
                                  remaining=f['cargo'] + f['provisions'])
        f['cargo'] -= amount
        target.grain += amount
        st.report(state, council, f['owner'], f['base'], 'sent', amount)
    if f['cargo']:
        st.report(state, council, f['owner'], target.id, 'waiting', f['cargo'])
    else:
        reset(f)


def navy(game,state,council,routes):
    rules = state.extension.get(operations.FIELD)
    if rules and rules['navy_turn'] >= state.turn:
        return
    reconcile(state,council,council[ind.FIELD])
    seats = None
    if rules:
        if rules['quay'] or any(f['mission']=='escort' for f in council['fleets'].values()):
            seats = public_granary.headquarters(game,state)
        rules['navy_turn'] = state.turn
        invalidate(game, state)
        for key, n in list(rules['quay'].items()):
            previous = council[ind.FIELD]['towns'][key]['owner']
            if state.cities[key].owner != previous:
                st.report(state, council, previous, key, 'lost_cargo', n)
                del rules['quay'][key]
                continue
            left = offload(game, state, council, key, n, seats)
            if left:
                rules['quay'][key] = left
            else:
                del rules['quay'][key]
    with strategic_granary.quote_commitments(state):
        _advance(game,state,council,routes,rules,seats)


def _advance(game,state,council,routes,rules,seats):
    p=council[ind.FIELD]
    ships=council['fleets']
    routes=st.lanes(game,state,routes)
    absent=game._march_ids(state)
    support={(r['owner'],r['target']) for r in state.extension['travel']['marches']
             if r['kind']=='attack' and r['status']!='returning'}
    ready=defaultdict(list)
    for ref,f in sorted(ships.items()):
        city=state.cities[f['base']]
        f['blocked']=False
        if rules:
            f['paid_turn'] = 0
        if f['sealed'] and state.day==21:
            if city.gold:
                city.gold-=1
            else:
                f['hp']=max(1,f['hp']-1)
        if not f['mission']:
            continue
        r=routes.get(f['route'])
        if (not r or rules and (st.other(r,city.id)!=f['target'] or f['crew']!=CREW)
                or f['captain'] in absent or f['enemy']!=state.cities[f['target']].owner or
                f['mission']=='blockade' and not st.hostile(state,city.owner,f['enemy'])):
            recall(state,council,f,game,seats)
            st.report(state,council,city.owner,city.id,'returned')
            continue
        cost=st.HULLS[f['hull']][3]
        if rules and f['mission']=='escort':
            if not f['remaining']:
                # Already berthed. Retry unloading without moving or fighting twice.
                deliver(state, game, council, f, seats)
                continue
            f['provisions'] -= cost
        else:
            if (strategic_granary.available(state,city) if rules else city.grain)<cost:
                st.report(state,council,city.owner,city.id,'unpaid')
                continue
            city.grain-=cost
            if rules and f['mission']=='patrol':
                f['paid_turn'] = state.turn
        f['remaining']=max(0,f['remaining']-1)
        if not f['remaining']:
            ready[f['route']].append((ref,f))
    for route,rows in ready.items():
        lead=next((s for _,s in rows if s['mission']=='blockade'),None)
        if lead:
            engagement(state,council,routes[route],
                       [s for _,s in rows if s['base']==lead['base'] and s['mission']=='blockade'],
                       [s for _,s in rows if s['base']==lead['target']],support,absent)
        for ref,f in rows:
            city=state.cities[f['base']]
            target=state.cities[f['target']]
            if f['hp']<=0:
                lost(state,council,f)
                state.soldiers['lost']+=f['crew']
                ind.count(p,'losses',f['hull'],1)
                st.report(state,council,f['owner'],city.id,'sunk')
                del ships[ref]
            elif f['mission']=='rebase':
                city.reserves+=f['crew']
                f.update(base=target.id,captain=None,crew=0)
                reset(f)
                note(state,p,city.owner,target.id,'rebase',f['hull'],1)
            elif rules and f['mission']=='escort':
                deliver(state, game, council, f, seats)
            elif f['mission']=='escort':
                n=min(st.HULLS[f['hull']][2],city.grain//4,public_granary.room(game,state,target))
                grain_rotation.move(state, city, target, n)
                city.grain-=n
                target.grain+=n
                st.report(state,council,f['owner'],city.id,'sent',n)
                reset(f)
            elif f['mission']=='patrol':
                st.report(state,council,city.owner,city.id,'patrol')


def validate(state,council,p,valid):
    counts=defaultdict(int)
    captains=set()
    modern=battle_survey.enabled(state)
    for ref,f in council['fleets'].items():
        valid(type(ref) is str and isinstance(f,dict) and
              set(f)-(naval_battle.FIELDS if modern else set())
              -({'cargo','provisions','paid_turn'} if operations.stage(state) else set())==
              {'base','crew','sealed','owner','captain','hull','hp','blocked','mission','route','target','enemy','remaining'})
        k=f['base']
        valid(k in state.cities and f['owner']==state.cities[k].owner and f['hull'] in TIERS
              and natural(f['hp'],1,100) and type(f['sealed']) is bool and type(f['blocked']) is bool
              and natural(f['remaining'],0,500) and natural(f['crew'],0,CREW) and f['crew'] in (0,CREW))
        if operations.stage(state):
            escort = f['mission']=='escort'
            valid(natural(f.get('cargo'), int(escort), st.HULLS[f['hull']][2] if escort else 0)
                  and natural(f.get('provisions')) and f['provisions']==(
                      f['remaining']*st.HULLS[f['hull']][3] if escort else 0)
                  and natural(f.get('paid_turn'), 0, state.turn if f['mission']=='patrol' else 0)
                  and (not f['mission'] or f['crew']==CREW)
                  and (not escort or f['enemy']==f['owner']))
        counts[k]+=1
        if f['captain'] is not None:
            valid(operations.command_id(state,f['captain']) and f['captain'] in state.cities[k].roster.officer_ids
                  and f['captain'] not in captains)
            captains.add(f['captain'])
        if modern:
            valid(f['order'] in naval_battle.ORDERS and f['formation'] in naval_battle.FORMATIONS)
        if f['mission']:
            valid(f['mission'] in (*st.MISSIONS,'rebase') and not f['sealed'] and f['captain'] is not None
                  and f['target'] in state.cities and f['target']!=k and type(f['route']) is str and f['route']
                  and (not f['blocked'] or f['mission']=='blockade'))
            if f['mission']=='rebase':
                counts[f['target']]+=1
        else:
            valid(not f['blocked'] and not f['remaining'] and f['mission']==f['route']==f['target']==f['enemy']=='')
    valid(all(n<=max(1,p['towns'][k]['yard']) for k,n in counts.items()))
