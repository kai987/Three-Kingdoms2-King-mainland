"""Opt-in city stores. A batch has one location and one use at a time."""
from functools import lru_cache
from math import ceil

from . import (operations, agriculture, cattle_freight, command_books, domestic,
               economic_regions, mining, workforce, strategy, strategy_economy)
from .errors import GameError

FIELD = 'industry'
LIMIT = 12
# Game prices, not historical output or exchange rates. Grain is quoted in hundreds.
PRICE = dict(horses=60, pack=32, iron=21, timber=17, rope=14, silk=30, salt=20,
             hide=18, tea=22, spice=29, rattan=17, tools=12, brocade=35, shield=49,
             bow=72, catapult=108, woodox=81, horsecart=95, vine=55, grain=10)
PRICE.update(mining.PRICE)
PRICE.update({k:v[0]*6//5 for k,v in strategy.HULLS.items()})
RANCH = set('wuwei zhangye jiuquan jincheng longxi tianshui anding dunhuang shuofang '
            'wuyuan yunzhong yanmen dingxiang shanggu yuyang dai liaoxi youbeiping '
            'danhan liucheng xihe east_xianbei zhangbei orkhon khovd tuul selenga '
            'kerulen wusun dayuan kangju'.split())
SOUTH = set('yunnan yongchang yuexi zangke jianning xinggu zhuti'.split())
HILLS = {'yinping','wudu'}
PONY = {'jiaozhi','jiuzhen','lingling','guiyang','rinan','dongye'}
ARMS = {'horses','shield','bow','catapult','vine'}
MACHINES = {'woodox','horsecart','pack'}
RESTRICTED = {'bow','catapult','vine'} | strategy.HULLS.keys()
# level, normal days, cost, materials, earliest game year
RECIPES = {
    'tools': (1,20,4,dict(iron=1,timber=1),0),
    'rope': (1,20,5,dict(timber=1),0),
    'shield': (1,30,10,dict(hide=1,timber=1),0),
    'brocade': (2,40,12,dict(silk=2),0),
    'catapult': (2,50,22,dict(timber=2,iron=1,rope=1),200),
    'bow': (2,40,18,dict(iron=1,timber=1,rope=1),0),
    'woodox': (2,50,16,dict(timber=1,iron=1),231),
    'horsecart': (3,50,19,dict(timber=2,iron=1),234),
    'vine': (2,40,15,dict(rattan=2,hide=1),0),
}
RECIPES.update(mining.RECIPES)
TECH = {'catapult','bow','woodox','horsecart','vine'}
COST = dict(iron=10,timber=8,silk=16,salt=9,hide=8,rattan=8,spice=14,tea=11)


def require(ok, message='生產條件已改變，請重新確認。'):
    if not ok:
        raise GameError(message)


def natural(n, low=0, high=10**9):
    return type(n) is int and low<=n<=high


def pool(state):
    return state.extension.get(strategy.KEY,{}).get(FIELD)


@lru_cache(maxsize=1024)
def region(key):
    area = economic_regions.region(key)
    rank = 3 if key in RANCH else 2 if key in SOUTH|HILLS else 1 if key in PONY else 0
    raw = set()
    crafts = set()
    if area in ('guanzhong','zhongyuan','hebei'):
        raw.add('iron')
        crafts.update(('catapult','tools'))
    if area in ('jingxiang','jiangdong','jianghuai','hanzhong','bashu','jingnan','lingnan'):
        raw.add('timber')
    if area in ('jiangdong','bashu','zhongyuan'):
        raw.add('silk')
    if key in SOUTH or area=='lingnan':
        raw.add('rattan')
        crafts.update(('shield','vine'))
    if area in ('hanzhong','bashu'):
        crafts.update(('bow','woodox','horsecart'))
    if key in ('shujun','qianwei','guanghan'):
        raw.add('salt')
        crafts.add('brocade')
    if rank or area in ('liaodong','northwest'):
        raw.add('hide')
    if area=='jingnan':
        raw.add('tea')
    if not raw:
        raw.add('spice' if area in ('lingnan','overseas') else 'timber')
    if key in ('hepu','jiaozhi','nanhai'):
        raw.add('spice')
    if area=='jianghuai':
        raw.add('salt')
    return rank,tuple(sorted(raw)),tuple(sorted(crafts)),area in ('jiangdong','jingxiang')


def materials(stage,key):
    raw = region(key)[1]
    return raw if stage<8 else tuple(g for g in raw if g not in ('iron','salt'))


def quarter(state):
    return state.year*4+(state.month-1)//3


def stock(row,good):
    return row['stock'].get(good,0)


def change(row,good,n):
    value = stock(row,good)+n
    require(natural(value,0,LIMIT))
    if value:
        row['stock'][good] = value
    else:
        row['stock'].pop(good,None)


def initial(state,city,stage):
    key = city.id
    rank = region(key)[0]
    row = dict(owner=city.owner,level=0,master=None,stock={},arms={},exports={},used={},
               mature=rank,brood=[],season=quarter(state),raised=0,works=[],yard=0,
               auto=False,spent=0,produced={},consumed={})
    if stage>=4:
        for good in materials(stage,key):
            change(row,good,min(3,LIMIT-stock(row,good)))
    return row


def enable(game,state,stage):
    require(natural(stage,3,8) and cattle_freight.book(state) is not None,
            '請先啟用官牛商隊運輸。')
    council = state.extension.setdefault(strategy.KEY,strategy.new_pool())
    p = council.get(FIELD)
    prior = p['stage'] if p else 2
    require(stage>prior)
    if not p:
        p = council[FIELD] = dict(stage=stage,towns={},knowledge={},orders=[],next=1,
            last=state.turn-1,archive=[],carrier=0,unclaimed={},combat={},notes=[],policy={},
            serial=1,planned=state.turn-1,losses={})
    p['stage'] = prior
    synchronize(state,council)
    p['stage'] = stage
    if stage>=8:
        p['mining'] = {}
    if prior<4<=stage:
        for key,r in p['towns'].items():
            for good in materials(stage,key):
                change(r,good,min(3,LIMIT-stock(r,good)))
        for key,old in council.pop('works',{}).items():
            r = p['towns'][key]
            r['level'] = old['level']
            if old['stock']:
                good = strategy_economy.product(key)
                # Old inventory takes precedence over opening resource grants.
                require(old['stock']<=LIMIT)
                change(r,good,min(old['stock'],LIMIT-stock(r,good)))
    if prior<5<=stage:
        from . import shipyards
        shipyards.migrate(state,council,p)
    synchronize(state,council)
    if prior<6<=stage:
        from . import merchandise
        merchandise.policies(game,state,p)


def synchronize(state,council):
    p = council[FIELD]
    if p['stage']>=8:
        mining.reconcile(state,p)
    for k,c in state.cities.items():
        row = p['towns'].get(k)
        if not row:
            row = p['towns'][k] = initial(state,c,p['stage'])
        if quarter(state)>row['season']:
            row.update(raised=0,season=quarter(state))
            row['mature']+=sum(n for q,n in row['brood'] if q<=row['season'])
            row['brood']=[a for a in row['brood'] if a[0]>row['season']]
        if row['owner']!=c.owner:
            if 'operational_rules' in state.extension:
                lost = state.extension['operational_rules']['quay'].pop(k, 0)
                if lost:
                    strategy.report(state,council,row['owner'],k,'lost_cargo',lost)
            row.update(owner=c.owner,master=None,exports={},auto=False)
        if row['master'] not in c.roster.officer_ids:
            row['master'] = None
    if p['stage']>=5:
        from . import shipyards
        shipyards.reconcile(state,council,p)
    if p['combat'] and (not state.battle or p['combat']['battle']!=state.battle['id']):
        p['combat'] = {}


def note(state,p,owner,key,code,good='',n=0):
    if owner==state.player:
        p['notes'].append(dict(turn=state.turn,city=key,code=code,good=good,n=n))
        del p['notes'][:-40]


def count(row,table,key,n):
    row[table][key] = row[table].get(key,0)+n


def consume(row,good,n):
    change(row,good,-n)
    count(row,'consumed',good,n)


def incoming(p):
    values = {}
    for order in p['orders']:
        for leg in order['cargo']:
            for k in (leg['from'],leg['to']):
                pair = k,leg['good']
                values[pair] = values.get(pair,0)+leg['amount']
    return values


def room(p,key,good,holds=None):
    r = p['towns'][key]
    reserved = (incoming(p) if holds is None else holds).get((key,good),0)
    return LIMIT-stock(r,good)-reserved-sum(w['good']==good for w in r['works'])


def pay(state,city,row,gold,grain=0,*,book=True):
    require(city.gold>=gold and city.grain>=grain,'金或糧不足。')
    if book:
        command_books.spend(state,city,'strategy')
    city.gold -= gold
    city.grain -= grain
    row['spent'] += gold


def ranch(state,city,p,r,op,n,holds=None):
    rank = region(city.id)[0]
    require(rank and natural(n,1,rank))
    if op=='breed':
        require(sum(a[1] for a in r['brood'])+n<=4*rank,'育成馬廄已滿。')
        pay(state,city,r,6*n,20*n)
        r['brood'].append([quarter(state)+4,n])
        return
    good = 'pack' if city.id in PONY else 'horses'
    require(r['raised']+n<=rank and r['mature']>=n and room(p,city.id,good,holds)>=n)
    pay(state,city,r,36*n,50*n)
    r['raised']+=n
    r['mature']-=n
    change(r,good,n)
    count(r,'produced',good,n)
    if 'city_revenue' in state.extension:
        from . import city_revenue
        city_revenue.produced(state,city.id,good,n)


def master(state,city,r,absent):
    k = r['master']
    return k is not None and k not in absent and k in city.roster.officer_ids and domestic._working(state,city.owner,k)


def blueprint(game,state,p,city,r,good,absent):
    level,days,cost,items,year = RECIPES[good]
    local = good in region(city.id)[2]
    known = good not in TECH or good in p['knowledge'].get(city.owner,[])
    allowed = ((good not in mining.RECIPES or p['stage']>=8) and state.year>=year and (good!='vine' or game.catalog.data['main_scenario']['group']=='if'))
    staffed = master(state,city,r,absent)
    return dict(level=level,days=days*4//5 if local else days,cost=cost,items=items,year=year,
                local=local,known=known,allowed=allowed,staffed=staffed,
                ready=staffed and allowed and r['level']>=level)


def crafting(game,state,p,city,r,op,good,absent,holds=None,batch=None,*,coal=False):
    require(good in RECIPES)
    plan = blueprint(game,state,p,city,r,good,absent)
    if coal:
        require(op=='craft' and good=='iron' and p['stage']>=8)
        plan.update(mining.COAL_IRON)
    require(plan['ready'],'須有合格監造、工坊等級與對應年代。')
    if op=='research':
        require(not plan['known'])
        pay(state,city,r,80)
        p['knowledge'].setdefault(city.owner,[]).append(good)
        return
    require(plan['known'] and room(p,city.id,good,holds)>0)
    require(sum(w['good'] in RECIPES for w in r['works'])<r['level'])
    require(all(stock(r,g)>=n for g,n in plan['items'].items()),'原料不足。')
    if p['stage'] >= 8:
        workforce.require(state, p, city.id, workforce.workshop(good)[1], batch)
    pay(state,city,r,plan['cost'])
    for g,n in plan['items'].items():
        change(r,g,-n)
    r['works'].append(dict(good=good,left=plan['days'],inputs=plan['items'].copy()))


def issue(state,city,p,r,good,n,*,game=None):
    require(natural(n,1,3) and stock(r,good)>=n)
    require(good=='horses' or p['stage']>=4)
    if good=='tools':
        metrics = state.extension['city_development']['cities'][city.id]
        from . import farmland
        require(metrics['land']+n<=(farmland.limit(game,city.id) if 'cropland' in metrics else 999))
        metrics['land']+=n
    else:
        require(good in ARMS and r['arms'].get(good,0)+n<=LIMIT)
        count(r,'arms',good,n)
    pay(state,city,r,0)
    change(r,good,-n)
    if good=='tools':
        count(r,'consumed',good,n)


def arm_battle(state,battle,row):
    """Charge only the first deployment of each commander in the current battle."""
    from . import siege
    p = pool(state)
    if not p:
        return
    if not p['combat'] or p['combat']['battle']!=battle['id']:
        p['combat'] = dict(battle=battle['id'],units={})
    held = p['combat']['units']
    for side,place in (('attackers','source'),('defenders','target')):
        ref = str(siege._main(battle,row,side)['id'])
        if ref in held:
            continue
        unit = held[ref] = {}
        r = p['towns'][battle[place]]
        pieces = [i for i in row['units'] if i['side']==side]
        for good,kind in (('horses','cavalry'),('bow','archer'),('shield','infantry'),
                          ('vine','infantry'),('catapult','general')):
            if good=='catapult' and (side!='attackers' or row.get('mode')!='siege'):
                continue
            if good=='vine' and 'shield' in unit:
                continue
            troops = sum(i['troops'] for i in pieces if i['kind']==kind)
            need = ceil(troops/50) if good=='horses' else int(bool(troops) or good=='catapult')
            n = min(r['arms'].get(good,0),need)
            if n:
                r['arms'][good]-=n
                count(r,'consumed',good,n)
                unit[good]=min(100,5000*n//troops) if good=='horses' else 100
                note(state,p,r['owner'],battle[place],'deploy',good,n)


def equipped_damage(state,actor,victim,piece,target,loss):
    p = pool(state)
    units = p['combat'].get('units',{}) if p else {}
    a = units.get(str(actor),{})
    b = units.get(str(victim),{})
    bonus = 8 if a.get('catapult') else 0
    if piece=='cavalry':
        bonus+=a.get('horses',0)//10
    if piece=='archer' and a.get('bow'):
        bonus+=8
    if target=='infantry':
        bonus-=10 if b.get('vine') else 6 if b.get('shield') else 0
    return loss*(100+bonus)//100


def gather(state,city,p,r,good,holds=None):
    require(good in materials(p['stage'],city.id) and room(p,city.id,good,holds)>0)
    pay(state,city,r,ceil(COST[good]*85/100))
    change(r,good,1)
    count(r,'produced',good,1)
    if 'city_revenue' in state.extension:
        from . import city_revenue
        city_revenue.produced(state,city.id,good)


def order(game,state,city,council,data):
    op = data.get('op')
    if op=='enable':
        strategy.check_keys(data,'op','stage')
        enable(game,state,data['stage'])
        return
    p = council.get(FIELD)
    require(p and isinstance(op,str))
    key = city.id
    r = p['towns'][key]
    good,n = data.get('good'),data.get('amount')
    require(isinstance(good,str) or good is None)
    def fields(*names):
        strategy.check_keys(data,'op',*names)
    if op=='city_market':
        from . import city_revenue
        fields('good','price')
        require(city_revenue.FIELD in state.extension and natural(data['price'],1) and
                data['price']==city_revenue.PRICES.get(good))
        city_revenue.sell(state,city,good)
        return
    if op.startswith('food_'):
        from . import food_trade
        return food_trade.order(game,state,city,data)
    if op in ('raise','breed'):
        fields('amount')
        ranch(state,city,p,r,op,n)
    elif op=='issue':
        fields('good','amount')
        issue(state,city,p,r,good,n,game=game)
    elif op in ('develop_site','pause_site','resume_site'):
        fields('site')
        mining.operate(state,p,city,data['site'],op)
    elif op=='policy':
        fields('good','reserve','limit','profit','partner')
        require(good in goods(p) and all(natural(data[k],0,LIMIT) for k in ('reserve','limit'))
                and natural(data['profit'],0,200) and isinstance(data['partner'],str)
                and (not data['partner'] or data['partner'] in game.catalog.factions))
        r['exports'][good] = {k:data[k] for k in ('reserve','limit','profit','partner')}
    elif op=='auto':
        fields('allow')
        require(p['stage']>=7 and type(data['allow']) is bool)
        if operations.stage(state)>=24:
            local = operations.layers(state, city)[2]
            operations.set_rights(state,city,'city',local | dict.fromkeys(operations.ECONOMY,data['allow']))
        else:
            r['auto'] = data['allow']
    elif op in ('buy','recall','extend','sell','cancel_supply'):
        from . import merchandise
        merchandise.execute(game,state,p,city,data)
    elif op=='ship':
        from . import shipyards
        require(p['stage']>=5)
        shipyards.execute(game,state,council,p,city,data)
    else:
        require(p['stage']>=4)
        if op=='gather':
            fields('good')
            gather(state,city,p,r,good)
        elif op=='upgrade':
            fields()
            require(r['level']<3)
            pay(state,city,r,(r['level']+1)*150)
            r['level']+=1
        elif op=='appoint':
            fields('actor')
            k = data['actor']
            require(type(k) in (int,str) and k in city.roster.officer_ids
                    and k not in game._march_ids(state) and domestic._working(state,city.owner,k))
            r['master']=k
        elif op in ('craft','research'):
            coal = 'fuel' in data
            if coal:
                fields('good','fuel')
                require(data['fuel']=='coal')
            else:
                fields('good')
            crafting(game,state,p,city,r,op,good,game._march_ids(state),coal=coal)
        else:
            require(False)


def goods(p):
    return _goods(p['stage'])


@lru_cache(maxsize=6)
def _goods(stage):
    if stage==3:
        return ('horses','pack')
    return tuple(g for g in PRICE if (stage>=5 or g not in strategy.HULLS)
                 and (stage>=8 or g not in mining.PRICE))


def policy(r,good):
    return r['exports'].get(good,dict(reserve=1 if good=='horses' else 0,
            limit=0 if good in RESTRICTED else 3,profit=0,partner=''))


def tick(game,state,council,routes):
    from . import merchandise
    p = council[FIELD]
    if p['last']>=state.turn:
        return
    p['last']=state.turn
    synchronize(state,council)
    absent = game._march_ids(state)
    # Lock one allocation for this whole shift. Completed work cannot free a
    # second shift of the same residents before the next ten-day boundary.
    batch = workforce.index(state, p)
    if 'market' in p:
        from . import civilian_market
        civilian_market.match(game, state, p, batch)
    labor = {}
    service = state.extension.get('taxation',{}).get('stage',0)>=3
    if service:
        from . import taxation, tax_service
    for k,r in p['towns'].items():
        c = state.cities[k]
        account = taxation.register(state,c) if service else None
        if account:
            account['shift'] = {}
        if batch and (r['works'] or k in batch.hosts or
                      (account and (account['project'] or k in batch.field or account['unpaid']))):
            labor[k] = workforce.allocate(state, p, k, batch)
        if c.owner!='neutral':
            for i,w in enumerate(list(r['works'])):
                if batch and not labor[k]['works'][i]:
                    continue
                if w['good'] in RECIPES and (not master(state,c,r,absent) or
                        w['good'] in TECH and w['good'] not in p['knowledge'].get(c.owner,[])):
                    continue
                w['left']-=10
                if w['left']<=0:
                    change(r,w['good'],1)
                    for g,n in w['inputs'].items():
                        count(r,'consumed',g,n)
                    count(r,'produced',w['good'],1)
                    if 'city_revenue' in state.extension:
                        from . import city_revenue
                        city_revenue.produced(state,k,w['good'])
                    r['works'].remove(w)
                    note(state,p,c.owner,k,'complete',w['good'],1)
        if state.day==21:
            r['used'].clear()
    if batch:
        if state.day == 21:
            mining.extract(state, p, labor)
        if service:
            for key,crew in labor.items():
                city = state.cities[key]
                if city.owner!='neutral':
                    tax_service.shift(state,city,state.extension['taxation']['cities'][key],crew)
        mining.progress(state, p, labor)
    merchandise.advance(game,state,p)


def view(game,state,council,ports,*,marching=None):
    p = council.get(FIELD)
    if not p:
        return None
    with agriculture.reading_duty(game,state):
        absent = game._march_ids(state) if marching is None else marching
        holds = incoming(p)
        from .shipyards import plans
        result = {}
        available = goods(p)
        if 'market' in p:
            from . import civilian_market as cm, diplomacy
            inbound = cm.incoming(p)
            wars = {f for pair in diplomacy.active_conflicts(state)[1] for f in pair}
        ledger = None
        if 'grain_delivery' in state.extension:
            from . import grain_delivery
            ledger = grain_delivery.snapshot(game, state, p)
        if operations.stage(state)>=24:
            workers = domestic._available(state,state.player,domestic._owned_ids(state,state.player),absent)
        for k,r in p['towns'].items():
            c = state.cities[k]
            if c.owner!=state.player:
                continue
            rank,_,_,port = region(k)
            raw = materials(p['stage'],k)
            result[k] = dict(ships=plans(state,p,k,{v['mode'] for v in ports.get(k,())},holds),rank=rank,local={g:ceil(COST[g]*85/100) for g in raw},
                shipwright=port,pony=k in PONY,
                free={g:room(p,k,g,holds) for g in available},policy={g:policy(r,g) for g in available},
                plans={g:blueprint(game,state,p,c,r,g,absent) for g in RECIPES
                       if p['stage']>=8 or g not in mining.RECIPES},
                officers=[i for i in c.roster.officer_ids if i not in absent and domestic._working(state,c.owner,i)])
            if 'market' in p:
                ctx = cm.climate(game,state, c)
                result[k]['rates'] = cm.rates(state, p, c, ctx, inbound, wars)
                result[k]['demand'] = {g:max(0, cm.target(ctx,g)-cm.supply(p,k,g,inbound))
                                       for g in available if g != 'grain'}
            if ledger:
                result[k]['grainLedger'] = ledger(c)
            if operations.stage(state)>=23:
                result[k]['commanders'] = [i for i in result[k]['officers'] if operations.command_id(state,i)]
            if operations.stage(state)>=24:
                result[k]['delegation'] = operations.preview(state,c,result[k]['officers'],workers,ledger(c))
        if p['stage']>=8:
            hosts = {k:ids for k,ids in mining.districts(frozenset(state.cities)).items() if k in result}
            batch = workforce.index(state, p)
            labor = {k: workforce.allocate(state, p, k, batch) for k in result}
            for k, record in labor.items():
                result[k]['labor'] = record
                for good, plan in result[k]['plans'].items():
                    plan['workers'] = workforce.workshop(good)[1]
                result[k]['plans']['iron']['coal'] = mining.COAL_IRON
            forecast = {i:lots for i,lots,_ in mining.production(state, p, hosts, holds, labor)}
            for k,ids in hosts.items():
                result[k]['extraction'] = {i:sum(forecast.get(i,{}).values()) for i in ids}
                result[k]['lots'] = {i:forecast[i] for i in ids if i in forecast}
        prices = PRICE if p['stage']>=8 else {g:v for g,v in PRICE.items() if g not in mining.PRICE}
        return dict(cities=result,goods=list(available),prices=prices)


def validate(game,state,council,valid):
    from . import merchandise, shipyards, route_network, route_hazards
    p=council[FIELD]
    valid(isinstance(p,dict) and set(p)=={'stage','towns','knowledge','orders','next','last','archive',
          'carrier','unclaimed','combat','notes','policy','serial','planned','losses'} |
          ({'mining'} if p.get('stage')==8 else set()) | ({'contracts'} if 'contracts' in p else set()) |
          ({'market'} if 'market' in p else set()))
    valid(natural(p['stage'],3,8) and cattle_freight.book(state) is not None
          and all(natural(p[k],1) for k in ('next','serial')) and natural(p['carrier'])
          and natural(p['last'],state.turn-1,state.turn-1) and natural(p['planned'],0,state.turn)
          and isinstance(p['towns'],dict) and p['towns'].keys()==state.cities.keys())
    if p['stage']>=8:
        mining.validate(state,p,valid)
    if 'contracts' in p:
        from . import supply_contracts
        supply_contracts.validate(game,state,p,valid)
    allowed = PRICE.keys() if p['stage']>=8 else PRICE.keys()-mining.PRICE.keys()
    valid(isinstance(p['policy'],dict) and all(k in game.catalog.factions and v in merchandise.POLICIES
          for k,v in p['policy'].items()) and isinstance(p['knowledge'],dict))
    for owner,values in p['knowledge'].items():
        valid(owner in game.catalog.factions and isinstance(values,list) and set(values)<=TECH and
              len(values)==len(set(values)))
    for field,cap in (('archive',64),('notes',40)):
        valid(isinstance(p[field],list) and len(p[field])<=cap)
        for entry in p[field]:
            valid(isinstance(entry,dict) and natural(entry['turn'],1,state.turn))
    for table in ('unclaimed','losses'):
        valid(isinstance(p[table],dict) and all(natural(n) for n in p[table].values()))
    for name in p['unclaimed']:
        owner,city,g=name.split('|')
        valid(owner in game.catalog.factions and city in state.cities and g in goods(p))
    active=p['combat']
    valid(isinstance(active,dict))
    if active:
        valid(state.battle and active['battle']==state.battle['id'] and isinstance(active['units'],dict))
        for a in active['units'].values():
            valid(isinstance(a,dict) and a.keys()<=ARMS and all(natural(v,0,100) for v in a.values()))
    valid(isinstance(p['orders'],list))
    ids=set()
    if p['orders']:
        data=game.catalog.data
        edges={e['id']:e for e in route_network.variants(data['travel_routes']+data.get('exploration_routes',[]))}
    market = p.get('market')
    bulk = isinstance(market, dict) and market.get('version') == 2
    delivery = 'grain_delivery' in state.extension
    extra = {'freightGrant'} if delivery else set()
    for r in p['orders']:
        valid(isinstance(r,dict) and set(r)==extra | ({'private'} if 'market' in p and 'private' in r else set()) | {'id','start','buyer','seller','source','target','cash',
              'cargo','escort','wait','reason','returning'} and natural(r['id'],1,p['next']-1)
              and r['id'] not in ids and natural(r['start'],1,state.turn) and natural(r['cash'],0,1000)
              and all(r[k] in game.catalog.factions for k in ('buyer','seller'))
              and r['target']!=r['source'] and all(r[k] in state.cities for k in ('source','target'))
              and type(r['escort']) is bool and type(r['returning']) is bool and natural(r['wait'])
              and (r['reason'] in ('','closed','ownership','relations','guard','passage','blockade','battle','storm')
                   or delivery and r['reason']=='warehouse' and not r['returning'])
              and isinstance(r['cargo'],list) and 1<=len(r['cargo'])<=1+int(p['stage']>=6))
        ids.add(r['id'])
        if len(r['cargo'])>1:
            valid(r['buyer']!=r['seller'] and r['cargo'][0]['good']!=r['cargo'][1]['good'])
        for index,item in enumerate(r['cargo']):
            a,b=(r['source'],r['target']) if not index else (r['target'],r['source'])
            valid(isinstance(item,dict) and set(item)=={'from','to','good','amount','legs','days','fee','market',
                  'node','step','elapsed','paid'} and item['from']==a and item['to']==b
                  and item['good'] in goods(p) and natural(item['amount'],1,
                      30 if (item['good']=='grain' and bulk
                             and len(r['cargo'])==1 and (r['escort'] or 'private' in r)) else 3)
                  and (not index or item['good'] in merchandise.PAYMENT)
                  and natural(item['days'],int(not r['returning']),180) and natural(item['elapsed'],0,item['days'])
                  and natural(item['fee'],1,240) and natural(item['paid'],0,item['fee'])
                  and isinstance(item['legs'],list) and natural(item['step'],0,len(item['legs']))
                  and item['node'] in state.cities and type(item['market']) is bool)
            if not r['returning']:
                valid(item['paid']==item['fee']*item['elapsed']//item['days'])
            prev=None if r['returning'] else a
            days=0
            for j,step in enumerate(item['legs']):
                edge=edges.get(step['route'])
                valid(edge and step['mode']==edge['mode'] and step['city'] in state.cities
                      and step['city'] in (edge['from'],edge['to'])
                      and natural(step['until'],days,item['days']))
                src=edge['from'] if step['city']==edge['to'] else edge['to']
                valid((prev is None or prev==src) and route_hazards._python_route_allowed(data,edge,src,step['city']))
                if item['good'] in strategy.HULLS:
                    valid(step['mode']!='land' and strategy.HULLS[item['good']][4] in (step['mode'],'both'))
                if item['step']==j:
                    valid(src==item['node'] and days<=item['elapsed']<step['until'])
                prev,days=step['city'],step['until']
            end=a if r['returning'] else b
            valid(days==item['days'] and (prev==end or not days and r['returning']))
            if delivery and index == 0:
                grant = r['freightGrant']
                valid(natural(grant, 0, item['fee']+5) and (not grant or
                      (r['buyer']==r['seller'] and r['escort'] and item['good']=='grain' and not r['cash'])))
            if item['step']==len(item['legs']):
                valid(item['node']==end and item['elapsed']==days)
        if r['reason']=='warehouse':
            valid(any(a['good']=='grain' for a in r['cargo'])
                  and all(a['step']==len(a['legs']) for a in r['cargo']))
    if 'market' in p:
        from . import civilian_market
        civilian_market.validate(state, p, valid)
    holds=incoming(p)
    for k,r in p['towns'].items():
        valid(isinstance(r,dict) and r.keys()==TOWN_FIELDS and r['owner']==state.cities[k].owner
              and natural(r['level'],0,3) and natural(r['yard'],0,3) and natural(r['raised'],0,region(k)[0])
              and natural(r['mature']) and natural(r['spent']) and natural(r['season'],0,quarter(state))
              and type(r['auto']) is bool and (r['master'] is None or r['master'] in state.officers))
        for table,maxval in (('stock',LIMIT),('arms',LIMIT),('used',LIMIT),('produced',10**9),('consumed',10**9)):
            values=r[table]
            valid(isinstance(values,dict) and values.keys()<=(ARMS if table=='arms' else allowed)
                  and all(natural(n,0,30 if bulk and table=='used' and g=='grain' else maxval)
                          for g,n in values.items()))
        valid(isinstance(r['brood'],list) and all(natural(q,0,quarter(state)+4) and natural(n,1,region(k)[0])
              for q,n in r['brood']) and sum(n for q,n in r['brood'])<=region(k)[0]*4)
        valid(isinstance(r['exports'],dict))
        for g,obj in r['exports'].items():
            valid(g in allowed and isinstance(obj,dict) and set(obj)=={'limit','reserve','profit','partner'}
                  and natural(obj['limit'],0,LIMIT) and natural(obj['reserve'],0,LIMIT) and natural(obj['profit'],0,200)
                  and (obj['partner']=='' or obj['partner'] in game.catalog.factions))
        valid(isinstance(r['works'],list) and len(r['works'])<=r['level']+2)
        for w in r['works']:
            valid(isinstance(w,dict) and set(w)=={'good','left','inputs'} and natural(w['left'],1,70)
                  and w['good'] in RECIPES.keys()|strategy.HULLS.keys() and isinstance(w['inputs'],dict)
                  and all(g in PRICE and natural(n,1,3) for g,n in w['inputs'].items()))
            if w['good'] in RECIPES:
                level,days,_,items,_ = RECIPES[w['good']]
                if w['good']=='iron' and 'coal' in w['inputs']:
                    items,days = mining.COAL_IRON['items'],mining.COAL_IRON['days']
                valid(p['stage']>=4 and (p['stage']>=8 or w['good'] not in mining.RECIPES)
                      and r['level']>=level and w['inputs']==items and w['left']<=days)
            else:
                valid(p['stage']>=5 and max(1,r['yard'])>=shipyards.TIERS[w['good']]
                      and w['left']<=shipyards.DAYS[w['good']])
        for g in set(r['stock'])|{w['good'] for w in r['works']}:
            valid(room(p,k,g,holds)>=0)
    for k,g in holds:
        valid(g=='grain' or room(p,k,g,holds)>=0)
    if p['stage']>=5:
        shipyards.validate(state,council,p,valid)


TOWN_FIELDS=set('owner level master stock arms exports used mature brood season raised works yard auto spent produced consumed'.split())
