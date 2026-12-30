"""Independent civil budgets, with no neutral army, treasury or command pool."""
from . import grain_rotation
from . import (city_economy, epidemics, farmland, grain_units, han_administration,
               public_granary, seismic_belts, seismic_damage, seismic_recovery as recovery,
               strategic_granary)
from .errors import GameError

FIELD = 'han_autonomy'
RATE = dict(land=40, area=35, industry=30, town=25, governance=40, wall=30,
            preparedness=40, repair=50, resettle=70, relief=100)


def month(state):
    return state.year*12 + state.month


def eligible(game):
    data = game.catalog.data
    if not data.get('han_authorities') or data['id'] != 'mainland184-02':
        return set()
    return {k for k in han_administration.PREFECTURES if data['initial_owners'].get(k)=='neutral'
            and data['city_history'].get(k,{}).get('authority_184',{}).get('kind')=='official'}


def account():
    return dict(action='', work=0, labor=0, cost=0, ration=0, timber=0, imports=0, exports=0, progress={})


def enable(game,state):
    if 'city_development' not in state.extension:
        raise GameError('地方自治需城池內政。')
    state.extension[FIELD] = dict(month=month(state),cities={k:account() for k in sorted(eligible(game))})


def local(state,key):
    return (key in state.extension.get(FIELD,{}).get('cities',{}) and
            state.cities[key].owner=='neutral')


def inhabited(state,key):
    return state.cities[key].owner!='neutral' or (local(state,key) and recovery._population(state,key)['population']>0)


def needs(state,key):
    town=state.extension['facilities']['cities'][key]['town']
    pop=recovery._population(state,key)['population']
    return city_economy.civilian_grain(pop,town,state=state)


def ready(state,key):
    """Keep two months of resident rations, including earmarked grain only once."""
    city=state.cities[key]
    return max(0,min(recovery._free_grain(state,city),city.grain-2*needs(state,key)))


def threatened(state):
    return {m['target'] for m in state.extension.get('travel',{}).get('marches',())
            if m.get('kind')=='attack'} | ({state.battle['target']} if state.battle else set())


def host_room(game,state,key,attacked=None):
    if not inhabited(state,key):
        return 0
    row=recovery._population(state,key)
    pop=row['population']
    site=recovery.sites(state).get(key,{})
    f=state.extension['facilities']['cities'][key]
    free=ready(state,key)
    if (not pop or not free or site.get('waiting') or f['damage']>=50 or
            key in (threatened(state) if attacked is None else attacked)):
        return 0
    if epidemics.enabled(state) and epidemics.isolated(state,key):
        return 0
    # The food ledger partitions the base yield. Never add it to the base again.
    harvest=state.extension.get('food',{}).get('cities',{}).get(key,{}).get('harvest',{})
    yield_=(sum(harvest['output'])-harvest['retained'] if harvest else
            city_economy.monthly_income(game,key,state)['grain'])
    due=max(1,needs(state,key))
    # Cash cannot buy a place. Current food pays the first two months, the
    # following season depends on the local harvest and any remaining stores.
    slots=min(free*pop//(2*due),max(0,free+3*(yield_-due))*pop//(5*due),
              recovery.batch(state,key),recovery._home_room(state,key))
    rate=min(100,50+row['governance'])*(100-2*f['damage'])
    if epidemics.enabled(state) and epidemics.active(state,key):
        rate//=2
    if local(state,key):
        rate=rate*RATE['resettle']//100
    return recovery.capacity(state,slots*rate//10000)


def _trade(game,state,keys,records):
    """One adjacent delivery per buyer per month. Never resell an incoming lot."""
    from . import industry
    if not keys:
        return {}
    danger=threatened(state)
    available={k:ready(state,k) for k in keys if k not in danger}
    edges=recovery._neighbors(game,state,set(keys),cross_border=True)
    seats=public_granary.headquarters(game,state)
    for buyer in available:
        city=state.cities[buyer]
        gap=min(2*needs(state,buyer)-city.grain,public_granary.room(game,state,city,seats))
        if gap<=0 or not city.gold:
            continue
        sellers=(k for k in edges[buyer] if k in available and available[k]>0 and buyer in edges[k])
        seller=max(sorted(sellers),key=available.get,default=None)
        if not seller:
            continue
        origin=state.cities[seller]
        unit=grain_units.amount(100)//industry.PRICE['grain']
        amount=min(gap,available[seller],city.gold*unit,grain_units.amount(500),
                   max(0,100_000_000-origin.gold)*unit)
        if not amount:
            continue
        price=(amount+unit-1)//unit
        city.gold-=price
        origin.gold+=price
        grain_rotation.move(state, origin, city, amount)
        city.grain+=amount
        origin.grain-=amount
        available[seller]-=amount
        records[buyer]['cost']+=price
        records[buyer]['imports']+=amount
        records[seller]['exports']+=amount
    # A local public works crew can buy one surplus log across the same open
    # roads. Keep the seller's last unit. Incoming wood is used immediately.
    return {k:sorted(s for s in edges[k] if s in available and k in edges[s])
            for k in available}


def _industry(state,key,p,holds,free):
    """Local raw collection and staffed civilian rope-making. One batch at most."""
    from . import industry,city_revenue
    if not p or p['stage']<4 or free<60 or not ready(state,key):
        return 0
    city=state.cities[key]
    town=p['towns'][key]
    if town['level'] and industry.stock(town,'timber') and industry.room(p,key,'rope',holds):
        good='rope'
        cost=industry.RECIPES[good][2]
        if city.gold<cost:
            return 0
        industry.consume(town,'timber',1)
    else:
        goods=[g for g in industry.materials(p['stage'],key) if industry.room(p,key,g,holds)>0]
        if not goods:
            return 0
        good=min(goods,key=lambda g:(industry.stock(town,g),g))
        cost=(industry.COST[good]*85+99)//100
        if city.gold<cost:
            return 0
    industry.pay(state,city,town,cost,book=False)
    industry.change(town,good,1)
    industry.count(town,'produced',good,1)
    city_revenue.produced(state,key,good)
    return 60


def _govern(game,state,key,report,p,free,sources):
    from . import industry
    city=state.cities[key]
    row=recovery._population(state,key)
    f=state.extension['facilities']['cities'][key]
    site=recovery.sites(state).get(key,{})
    home=p['towns'][key] if p and p['stage']>=4 else None
    pop=row['population']
    town=f['town']
    room=ready(state,key)
    if not pop:
        return
    if city.grain>=2*needs(state,key) and row['governance']>=50 and not f['damage'] and not (
            epidemics.enabled(state) and epidemics.active(state,key)):
        step=seismic_belts.population_step(state)
        row['population']+=min(recovery._home_room(state,key),pop*row['governance']//(100000*step)*step)
    if not room or free<50:
        return
    wall=seismic_damage.wall_loss(state,key)
    land_limit=farmland.limit(game,key) if 'cropland' in row else 999
    area=farmland.reclamation(game,key,row,5,state) if 'cropland' in row else 0
    choices=[]
    if f['damage']:
        choices.append('repair')
    if site.get('waiting') and not f['damage']:
        choices.append('resettle')
    if row['governance']<75:
        choices.append('governance')
    if f['preparedness']<60:
        choices.append('preparedness')
    # Rotate lower priorities, so plentiful arable land cannot starve all crafts.
    secondary=[]
    if row['land']<land_limit:
        secondary.append('land')
    if area:
        secondary.append('area')
    if (home and home['level']<3) or ('city_revenue' not in state.extension and row['industry']<999):
        secondary.append('industry')
    if wall:
        secondary.append('wall')
    if town<3:
        secondary.append('town')
    if secondary:
        offset=(month(state)+sum(map(ord,key)))%len(secondary)
        choices.extend(secondary[offset:]+secondary[:offset])
    for action in choices:
        wood=int(action in ('town','wall','industry','repair','preparedness') and home is not None)
        gold=30 if action=='town' else 15
        supplier=None
        if wood and not industry.stock(home,'timber'):
            price=industry.PRICE['timber']
            supplier=next((k for k in sources if industry.stock(p['towns'][k],'timber')>1
                           and state.cities[k].gold<=100_000_000-price),None)
            if supplier:
                gold+=price
            elif action in ('preparedness','repair','wall'):
                # Earthen levees and rammed-earth repairs use a second crew.
                if free<100:
                    continue
                wood=0
            else:
                continue
        ration=grain_units.amount(5)
        if action=='resettle':
            ration=min(room,recovery.capacity(state,site['waiting']),recovery._home_room(state,key),
                       recovery.capacity(state,recovery.batch(state,key)*RATE[action]//100))
        if city.gold<gold or not ration or room<ration:
            continue
        city.gold-=gold
        city.grain-=ration
        if supplier:
            state.cities[supplier].gold+=price
            industry.change(p['towns'][supplier],'timber',-1)
            industry.change(home,'timber',1)
        if wood:
            industry.consume(home,'timber',1)
        progress=report['progress']
        base=1 if action=='town' or action=='industry' and home and home['level']<3 else 5
        n,progress[action]=divmod(progress.get(action,0)+base*RATE[action],100)
        if action=='resettle':
            recovery.house(state,key,ration,assisted=True)
        elif action in ('repair','wall'):
            structural=min(n,site.get('damage',0))
            if site:
                recovery.rebuild(state,key,n)
            if action=='repair':
                f['damage']=max(0,f['damage']-(n-structural))
        elif action=='preparedness':
            f[action]=min(100,f[action]+n)
        elif action=='town':
            f[action]+=n
        elif action=='area':
            extra=min(area,farmland.reclamation(game,key,row,n,state))
            if farmland.clearance(game,state,key,row):
                if extra:
                    farmland.queue(state,key,extra)
            else:
                row['cropland']+=extra
        elif action=='industry' and home and home['level']<3:
            home['level']+=n
        else:
            cap=land_limit if action=='land' else 100 if action=='governance' else 999
            row[action]=min(cap,row[action]+n)
        labor=100 if home and not wood and action in ('preparedness','repair','wall') else 50
        report.update(action=action,work=ration if action=='resettle' else n,cost=gold,labor=labor,ration=ration,timber=wood)
        return


def settle(game,state):
    pool=state.extension.get(FIELD)
    if not pool or pool['month']>=month(state):
        return
    pool['month']=month(state)
    from . import industry,workforce
    p=industry.pool(state)
    records=pool['cities']
    keys=[]
    for k,row in records.items():
        if not local(state,k):
            row.update(account())
            continue
        row.update(account(),progress=row['progress'])
        if inhabited(state,k) and not (epidemics.enabled(state) and epidemics.isolated(state,k)):
            keys.append(k)
    with strategic_granary.quote_commitments(state):
        neighbors=_trade(game,state,keys,records)
        hands=workforce.index(state,p) if p and p['stage']>=8 else None
        holds=industry.incoming(p) if p else None
        for key in keys:
            report=records[key]
            if report['imports']:
                report.update(action='relief',work=report['imports'])
                continue
            free=workforce.allocate(state,p,key,hands)['free'] if hands else recovery._population(state,key)['population']//10
            _govern(game,state,key,report,p,free,neighbors.get(key,()))
            if report['action'] not in ('repair','resettle','relief'):
                before=state.cities[key].gold
                report['labor']+=_industry(state,key,p,holds,free-report['labor'])
                report['cost']+=before-state.cities[key].gold


def validate(game,state):
    pool=state.extension[FIELD]
    if (not isinstance(pool,dict) or set(pool)!={'month','cities'} or pool['month']!=month(state)
        or type(pool['cities']) is not dict or set(pool['cities'])!=eligible(game)):
        raise ValueError('Invalid prefecture roster')
    for r in pool['cities'].values():
        if (type(r) is not dict or set(r)!=set(account()) or r['action'] not in ('',*RATE)
                or any(type(r[k]) is not int or r[k]<0 for k in r.keys()-{'progress','action'})
                or type(r['progress']) is not dict or not r['progress'].keys()<=RATE.keys()
                or any(type(n) is not int or not 0<=n<100 for n in r['progress'].values())):
            raise ValueError('Invalid local accounts')
