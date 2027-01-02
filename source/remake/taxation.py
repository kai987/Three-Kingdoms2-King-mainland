"""Opt-in rent and household levies. The ordinary receipt already includes Q.

Only the campaign month boundary posts tax receipts. The meal phase can release
private stores only for an actual resident shortfall. Neither path mints crops.
"""
from . import (agriculture, city_development, city_economy, city_revenue,
               command_books, disaster_costs, farmland, industry, public_granary,
               regional_hazards, strategic_granary, strategy)
from .errors import GameError
from . import tax_service as service

FIELD = 'taxation'
RATES = range(126)
NORMAL = dict(land=100, household=100, cloth=0, relief=False)
WEAVERS = 50
SILK = industry.PRICE['silk']
period = city_revenue.period


def compatible(state):
    return (city_revenue.FIELD in state.extension and
            state.extension.get('food', {}).get('stage') == 3 and public_granary.enabled(state))


def enable(state, stage):
    if not industry.natural(stage, 1, 5) or not compatible(state):
        raise GameError('賦役需要民市、糧肉魚及官倉。')
    state.extension[FIELD] = dict(stage=stage, month=period(state), cities={})
    for city in state.cities.values():
        register(state, city)
    if stage==5:
        state.extension[FIELD]['planned'] = 0
        service.events(None,state)


def register(state, city):
    accounts = state.extension[FIELD]['cities']
    old = accounts.get(city.id)
    if old and old['owner'] == city.owner:
        return old
    # A local claim survives conquest. Incoming rulers decide whether to
    # resume repayments. The previous ruler's levy order is never inherited.
    debt = old['debt'] if old else {}
    if debt:
        debt['accepted'] = debt['issuer'] == city.owner
    row = dict(owner=city.owner, policy=NORMAL.copy(), raised=0, war=0, reserve=old['reserve'] if old else 0,
               debt=debt, last={}, aid=0, closed=state.extension[FIELD]['month'])
    stage = state.extension[FIELD]['stage']
    if stage>=3:
        service.initialize(row,old,stage)
        if old and 'deposit' in old['project']:
            from . import fiscal
            fiscal.refund(city, old['project'])
    if 'fiscal_balance' in state.extension:
        from . import fiscal
        fiscal.initialize_receipt(state, row)
        if state.extension.get(fiscal.FIELD) in (3, 4):
            from . import grain_flow
            row['flow'] = grain_flow.receipt(state,old)
    accounts[city.id] = row
    return row


def fronts(state):
    result = set()
    for m in state.extension.get('travel', {}).get('marches', ()):
        if m['kind']=='attack':
            result.update((m['source'],m['target']))
    if state.battle:
        result.add(state.battle['target'])
    return result


def frontline(game, state, city, fighting):
    return city.id in fighting or agriculture.frontier(game, state, city)


def policy_valid(p, stage):
    keys = NORMAL.keys() if stage<3 else NORMAL.keys() | {'service'}
    return (type(p) is dict and p.keys()==keys and
            (stage<3 or (type(p['service']) is int and p['service'] in service.CAPS)) and type(p['relief']) is bool and
            all(type(p[k]) is int and p[k] in RATES for k in ('land','household')) and
            industry.natural(p['cloth'],0,2) and
            (stage>=2 or not (p['relief'] or p['cloth'] or p['land']>100)))


def order(game, state, city, data, *, routine=False):
    pool = state.extension.get(FIELD)
    if not pool:
        raise GameError('本局尚未啟用賦役。')
    rows = pool['cities']
    if data['action'] in ('repair_district','cancel_repair','census','edict'):
        strategy.check(pool['stage']>=3)
        return service.order(game,state,city,rows[city.id],data)
    if data['action']=='accept_tax_debt':
        strategy.check_keys(data)
        debt = rows[city.id]['debt']
        strategy.check(debt and not debt['accepted'])
        command_books.spend(state,city,'strategy')
        debt['accepted'] = True
        return
    strategy.check_keys(data,'scope','policy')
    p = data['policy']
    strategy.check(policy_valid(p,pool['stage']))
    scope = data['scope']
    if scope=='realm':
        keys = [k for k,c in state.cities.items() if c.owner==city.owner]
    elif scope=='district':
        groups = state.extension[strategy.KEY].get('districts',{}).values()
        keys = next((d['members'] for d in groups if d['owner']==city.owner and city.id in d['members']),[])
    else:
        strategy.check(scope=='city')
        keys = [city.id]
    strategy.check(keys and all(state.cities[k].owner==city.owner for k in keys))
    changed = [k for k in keys if rows[k]['policy']!=p]
    if not changed:
        raise GameError('賦役政令未變。')
    wartime = max(p['land'],p['household'])>100
    fighting = fronts(state) if wartime or p.get('service',0)>5 else set()
    increases = set()
    for key in changed:
        row = rows[key]
        if wartime and (row['debt'] or service.strained(row) or not frontline(game,state,state.cities[key],fighting)):
            raise GameError('戰時加徵限無欠糧的前線城池，請按城調整。')
        if p.get('service',0)>row['policy'].get('service',0) and (
                service.strained(row) or (p['service']>5 and (
                    row['debt'] or not frontline(game,state,state.cities[key],fighting)))):
            raise GameError('重役後不可增役，超過百分之五的役額限無欠糧的前線。')
        for field in ('land','household'):
            previous = row['policy'][field]
            ceiling = 75 if previous < 75 else 100 if previous < 100 else 125
            if p[field]>ceiling or (p[field]>previous and period(state)-row['raised']<3):
                raise GameError('三個月內只能上調一次，每次一檔。')
            if p[field]>previous:
                increases.add(key)
    # Routine relief is an internal month-end reduction, never a payload flag.
    if routine:
        from . import fiscal
        current = rows[city.id]['policy']
        strategy.check(fiscal.enabled(state,2) and state.phase=='ai' and state.day==21
                       and city.owner not in (state.player,'neutral') and scope=='city'
                       and data['action']=='levy' and p['cloth']==current['cloth']
                       and p['relief']>=current['relief']
                       and all(p[k]<=current[k] for k in ('land','household','service')))
    else:
        command_books.spend(state,city,'strategy')
    for key in changed:
        row = rows[key]
        row['policy'] = p.copy()
        if key in increases:
            row['raised'] = period(state)
        row['war'] = (row['war'] or 3) if wartime else 0
        if pool['stage']>=3:
            row['mobilized'] = (row['mobilized'] or 3) if p['service']>5 else 0


def weave_jobs(state, key, free):
    policy = state.extension[FIELD]['cities'][key]['policy']
    if not policy['cloth'] or not policy['household'] or 'silk' not in industry.region(key)[1]:
        return 0
    return min(policy['cloth'],free//WEAVERS)*WEAVERS


def terms(incoming, area, mouths, estate, rate, reserve, room, scale=(1,1)):
    """B: apply the difference once, after seasonal yields, farm shares and storage."""
    quota = min(area,max(0,incoming-mouths-estate))
    quota = quota*scale[0]//scale[1]
    bill = quota*rate//100
    rebate = max(0,quota-bill)
    requested = max(0,bill-quota)
    loan = min(requested,reserve//2,max(0,room-incoming))
    return quota, rebate, requested, loan


def repayment(debt, month, safe):
    if not debt or not debt['accepted']:
        return 0
    age = max(0,month-debt['issued'])
    due = debt['principal'] if age>=3 else (debt['principal']//3)*age
    return min(max(0,due-debt['paid']),max(0,safe))


def batch(game, state, seats=None, *, posting=False):
    """Discard this index on any new action, ownership change or calendar step."""
    pool = state.extension[FIELD]
    if posting and pool['month']+1!=period(state):
        raise ValueError('Tax period already posted or skipped')
    rows = pool['cities']
    forecast = not posting and pool['stage']>=2
    holds = industry.incoming(industry.pool(state)) if forecast or any(r['policy']['cloth'] for r in rows.values()) else {}
    # Book all prior claims before crediting any city's crop. Never repay from
    # strategic reserves or grain pledged to a convoy or marching force.
    borrowers = [k for k,r in rows.items() if r['debt'] and r['debt']['accepted']]
    with strategic_granary.quote_commitments(state):
        free = {k:strategic_granary.available(state,state.cities[k]) for k in borrowers}
    garrisons = city_economy.garrison_grain(game,state) if posting and borrowers else {}
    return dict(seats=seats if seats is not None else public_granary.headquarters(game,state),
                free=free, fighting=fronts(state), holds=holds, garrisons=garrisons,
                month=pool['month']+1, hazards=regional_hazards.current(state))


def quote(game,state,city,index,grain,revenue,estate,staff,*,area=None,garrison=None,draft=None,free_workers=0, district=None):
    key = city.id
    pool = state.extension[FIELD]
    row = pool['cities'][key]
    policy = row['policy']
    development = state.extension['city_development']['cities'][key]
    town = city_economy.town_level(game,state,key)
    population = development['population']
    if area is None:
        workers,_ = city_development.field_workers(game,state,key,population,town)
        area,_ = farmland._worked(farmland.district(game,key,state),development['cropland'],workers)
    mouths = city_economy.civilian_grain(population,town,state=state)
    room = public_granary.room(game,state,city,index['seats'])
    incoming = min(room,grain)
    danger = (district or disaster_costs.district(game,state,key)) if pool['stage']>=2 else None
    level = danger['level'] if danger else max(index['hazards'].get(key,{}).values(),default=0)
    front = frontline(game,state,city,index['fighting'])
    if garrison is None:
        garrison = index['garrisons'].get(key,0)
    safe = index['free'].get(key,0)-mouths-garrison
    silk_room = industry.room(industry.pool(state),key,'silk',index['holds']) if staff or draft is not None else 0
    top_land,top_house = limits(row,front,level,policy['relief'])
    land,household = min(policy['land'],top_land),min(policy['household'],top_house)
    roll = service.listed(row,population)
    scale = (roll,max(population,1)) if pool['stage']>=4 else (1,1)
    exempt = row.get('edicts',{}).get('hebei')=='adopted' and service.eligible_event(state,city,'hebei')
    if exempt:
        land = 0
    leg = rent(row,index['month'],incoming,area,mouths,estate,land,room,safe,scale)
    if pool['stage']>=4:
        leg.update(population=population,listed=roll,outside=leg.pop('excluded'))
    else:
        leg.pop('excluded')
    due = revenue['households']*household*scale[0]//(100*scale[1])
    if draft is not None:
        # Four cheap arithmetic alternatives, reusing one physical assessment.
        # Relief caps the selected rates; it cannot increase either rate.
        available = staff + free_workers
        capacity = min(2,available//WEAVERS,silk_room) if 'silk' in industry.region(key)[1] else 0
        caps = [limits(row,front,level,auto) for auto in (False,True)]
        if exempt:
            caps = [(0,h) for _,h in caps]
        draft.update(limits=caps,scale=scale,safe=safe,
                     repayment=repayment(row['debt'],index['month'],row['debt'].get('principal',0)),
                     price=SILK,capacity=capacity,land={},household={})
        for rate in (0,75,100,125):
            alt = leg if rate==land else rent(row,index['month'],incoming,area,mouths,estate,rate,room,safe,scale)
            draft['land'][str(rate)] = [alt['accepted']-alt['paid'],alt['rebate'],alt['loan'],alt['paid']]
            draft['household'][str(rate)] = revenue['households']*rate*scale[0]//(100*scale[1])
    silk = min(policy['cloth'],staff//WEAVERS,due//SILK,silk_room)
    return dict(month=index['month'],level=level,front=front,land=land,household=household,
                area=area,mouths=mouths,estate=estate,base=incoming,opening=row['reserve'],
                room=room,house=revenue['households'],tax=revenue['tax'],due=due,
                silk=silk,cash=due-silk*SILK+revenue['tax'],**leg)


def limits(row,front,level,relief):
    if relief and level>=2:
        return (75,100) if level==2 else (0,75)
    maximum = 125 if front and level<3 and not row['debt'] and not service.strained(row) else 100
    return maximum,maximum


def rent(row,month,incoming,area,mouths,estate,land,room,safe,scale):
    quota,rebate,request,loan = terms(incoming,area,mouths,estate,land,row['reserve'],room,scale)
    excluded = min(area,max(0,incoming-mouths-estate))-quota
    amount = incoming-rebate+loan-excluded
    paid = repayment(row['debt'],month,safe+amount)
    return dict(excluded=excluded,quota=quota,rebate=rebate,request=request,loan=loan,paid=paid,accepted=amount)


def post(game,state,city,index,income,revenue,split,staff):
    """Called once per owned city after food separation, before granting the regular income."""
    pool = state.extension[FIELD]
    row = register(state,city)
    if row['closed'] != pool['month'] or index['month']!=period(state) or pool['month']+1!=period(state):
        raise ValueError('Duplicate city tax receipt')
    q = quote(game,state,city,index,income['grain'],revenue,split.get('public',0),staff)
    row.update(closed=index['month'],last=q,aid=0)
    if q['silk']:
        industry.change(industry.pool(state)['towns'][city.id],'silk',q['silk'])
    if pool['stage']>=2:
        row['reserve'] += q['rebate']+q['paid']-q['loan']
    if q['loan']:
        row['debt'] = dict(issued=index['month'],issuer=city.owner,principal=q['loan'],paid=0,accepted=True)
    elif q['paid']:
        debt = row['debt']
        debt['paid'] += q['paid']
        if debt['paid']==debt['principal']:
            row['debt'] = {}
    if row.get('mobilized'):
        row['mobilized'] -= 1
        if not row['mobilized'] or not q['front'] or row['debt'] or service.strained(row):
            row['mobilized'] = 0
            row['policy']['service'] = 2
    if row['war']:
        row['war'] -= 1
        if not row['war'] or not q['front'] or q['loan']:
            row['war'] = 0
            for k in ('household','land'):
                row['policy'][k] = min(100,row['policy'][k])
    # Gross yields drive the original overflow ledger. Only the ordinary
    # receipt (net of rebates, excluding borrowed stocks) can earn bonuses.
    public_granary.credit_crop(game,state,city,income['grain']+q['loan'],index['seats'])
    city.grain -= q['rebate']+q['paid']+q.get('outside',0)
    return dict(income,grain=income['grain']-q['rebate']-q.get('outside',0),gold=q['cash'])


def close(state,index):
    pool = state.extension[FIELD]
    if pool['month']+1!=index['month'] or index['month']!=period(state):
        raise ValueError('Invalid tax month')
    for key,row in pool['cities'].items():
        if state.cities[key].owner=='neutral':
            row['closed'] = index['month']
        if row['closed']!=index['month']:
            raise ValueError('Missing city tax receipt')
    pool['month'] = index['month']


def help_residents(state,city,missing,residents,served):
    """After food.serve, before losses. Troops cannot draw on private stocks."""
    row = state.extension[FIELD]['cities'][city.id]
    aid = min(row['reserve'],missing,max(0,residents-served))
    if aid:
        row['reserve'] -= aid
        row['aid'] += aid
        meal = state.extension['food']['cities'][city.id]['meal']
        meal['grain'] += aid
        meal['missing'] -= aid
    return aid


def preview(game,state,city,index,entry,menu,factors,upkeep,labor, *, prevention=None):
    """Reuse the caller's food, labor and town reports; no settlement or stock reservation."""
    draft = {} if city.owner==state.player else None
    # Every officer quote includes the same district level. A town with
    # no eligible officer still needs an independent damage assessment.
    district = next(iter(prevention.values())).get('cost_basis') if prevention else None
    q = quote(game,state,city,index,menu['grain'],entry['revenue'],
              entry.get('farm_output',{}).get('public',0),menu.get('weavers',0),
              area=factors['fields']['crop_worked'],garrison=upkeep,draft=draft,
              free_workers=labor.get('free',0), district=district)
    if draft is not None:
        entry['levy_choices'] = draft
    entry['assessment'] = q
    if draft is not None and 'fiscal_balance' in state.extension:
        from . import fiscal
        keep, food = fiscal.floors(state,city)
        q['protected'] = dict(gold=keep,grain=food,months=fiscal.MONTHS)
        if fiscal.revised(state):
            q['protected'].update(fiscal.works_view(state, city))
    entry['income']['gold'] = q['cash']
    entry['income']['grain'] -= q['rebate']+q.get('outside',0)
    return q


def validate(game,state):
    def check(ok):
        if not ok:
            raise ValueError('Invalid city tax ledger')

    nat = industry.natural
    data = state.extension[FIELD]
    now = period(state)
    check(type(data) is dict and set(data)==({'stage','month','cities','planned'} if data.get('stage')==5 else {'stage','month','cities'})
          and (data.get('stage')!=5 or nat(data['planned'],0,state.turn)) and compatible(state)
          and nat(data['stage'],1,5) and nat(data['month'],now,now)
          and type(data['cities']) is dict and data['cities'].keys()==state.cities.keys())
    fields = set('owner policy raised war reserve debt last aid closed'.split())
    receipt = set('month level front land household area mouths estate base opening room quota rebate request loan paid accepted house tax due silk cash'.split())
    if data['stage']>=3:
        fields.update(service.fresh(data['stage']))
    if data['stage']>=4:
        receipt.update(('population','listed','outside'))
    from . import fiscal
    if fiscal.FIELD in state.extension:
        fields.add('stipend')
        if fiscal.revised(state, 2):
            fields.add('settlement')
        if state.extension.get(fiscal.FIELD) in (3, 4):
            from . import grain_flow
            fields.add('flow')
    for key,r in data['cities'].items():
        check(type(r) is dict and set(r)==fields and r['owner']==state.cities[key].owner
              and policy_valid(r['policy'],data['stage']) and nat(r['raised'],0,now)
              and nat(r['closed'],now,now) and nat(r['war'],0,3) and nat(r['reserve']) and nat(r['aid'])
              and bool(r['war'])==(max(r['policy']['land'],r['policy']['household'])>100))
        if data['stage']>=3:
            service.validate(state,key,r,data['stage'],check,now)
            if fiscal.FIELD in state.extension:
                fiscal.check_stipend(r,check)
                if 'flow' in fields:
                    check(grain_flow.valid(state,r['flow']))
                if fiscal.revised(state, 2):
                    bill = r['settlement']
                    check(type(bill) is dict)
                    extra = bill.keys() - {'paid', 'covered', 'issued'}
                    check(not extra or (state.extension.get('civic_affairs', {}).get('version') == 4
                          and extra in ({'grain_drawn'}, {'grain_covered'}) and all(bill[k] for k in extra)))
                    check({'paid', 'covered', 'issued'} <= bill.keys()
                          and all(nat(value) for value in bill.values())
                          and bill['issued'] <= r['stipend'].get('gold', 0)
                          and not (bill['covered'] and (bill['paid'] or bill['issued'])))
        d,q = r['debt'],r['last']
        check(type(d) is dict and type(q) is dict and not (r['war'] and d))
        if data['stage']==1:
            check(not (d or r['reserve'] or r['aid']))
        if d:
            check(set(d)=={'issuer','issued','principal','paid','accepted'}
                  and type(d['issuer']) is str and d['issuer'] in game.catalog.factions
                  and nat(d['issued'],1,now) and nat(d['principal'],1)
                  and nat(d['paid'],0,d['principal']-1) and type(d['accepted']) is bool)
        if q:
            check(set(q)==receipt and type(q['front']) is bool and all(nat(v) for k,v in q.items() if k!='front'))
            scale = (1,1)
            if data['stage']>=4:
                check(q['listed']<=q['population'] and
                      q['outside']+q['quota']==min(q['area'],max(0,q['base']-q['mouths']-q['estate'])))
                scale = (q['listed'],max(1,q['population']))
            check(q['month']==now and q['level']<=3 and q['land'] in RATES and q['household'] in RATES
                  and q['due']==q['house']*q['household']*scale[0]//(100*scale[1]) and q['silk']<=2 and q['due']>=q['silk']*SILK
                  and q['cash']==q['due']+q['tax']-q['silk']*SILK
                  and q['base']<=q['room']
                  and (q['quota'],q['rebate'],q['request'],q['loan'])==
                      terms(q['base'],q['area'],q['mouths'],q['estate'],q['land'],q['opening'],q['room'],scale)
                  and q['accepted']==q['base']-q['rebate']+q['loan']-q.get('outside',0)
                  and (not q['loan'] or (q['front'] and q['level']<3 and not q['paid']))
                  and (data['stage']==1 or
                       r['reserve']+r['aid']==q['opening']+q['rebate']+q['paid']-q['loan'])
                  and (not q['loan'] or (d and d['issued']==now and d['principal']==q['loan']))
                  and (data['stage']>=2 or not (q['silk'] or q['request'] or q['paid'] or q['opening'])))
