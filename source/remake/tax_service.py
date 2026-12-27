"""Actual ten-day labor, monthly registration and local fiscal measures."""
from . import command_books, fiscal, industry, mining, payroll, strategy
from .errors import GameError

CAPS = (0, 2, 5, 8)
CREWS = (200, 600, 1200)
CENSUS = 20
# Dates below the year are scenario conventions. Only open the local decision
# while its seat belongs to the appropriate administration.
EDICTS = {
    'hebei': ('wei', 'wei', (204, 9), (204, 12), '河北蠲租'),
    'quota': ('wei', 'wei', (205, 1), (263, 12), '河北租調定額'),
    'salt': ('shujun', 'shu', (214, 7), (263, 12), '蜀中鹽錦雇役'),
    'survey': ('changsha', 'wu', (235, 1), (236, 12), '臨湘核田簿'),
    'reform': ('wei', 'wei', (264, 1), (265, 12), '罷屯田官'),
}


def fresh(stage):
    data = dict(shift={}, project={}, mobilized=0, unpaid=0, days=0, hungry=0, history=[])
    if stage>=4:
        data.update(hidden=0, restored=0, census=False)
    if stage>=5:
        data.update(sales=0, grant=0, edicts={})
    return data


def initialize(row, old, stage):
    row['policy']['service'] = 2
    row.update(fresh(stage))
    if old:
        # An occupation cancels pending orders, never actual work or unpaid wages.
        for k in ('shift','unpaid','days','hungry','history','hidden','edicts'):
            if k in old:
                row[k] = old[k]


def residents(state, key):
    return state.extension['city_development']['cities'][key]


def listed(row, people):
    return max(0, people-row.get('hidden',0))


def strained(row):
    return bool(row.get('history') and row['history'][-1]['heavy'])


def safe_cash(state, city):
    months = fiscal.MONTHS if fiscal.enabled(state) else 1
    return max(0,city.gold-months*payroll.monthly_due(state,city)['gold'])


def discretionary(state,city,row):
    if fiscal.enabled(state):
        return max(0,city.gold-fiscal.floors(state,city)[0])
    return safe_cash(state,city)-row['unpaid']


def order(game,state,city,row,data,*,eligible=None):
    from . import domestic, specialists, workforce
    action = data['action']
    if action=='repair_district':
        strategy.check_keys(data,'workers')
        size = data['workers']
        strategy.check(type(size) is int and size in CREWS and not row['project'])
        if residents(state,city.id)['governance']>=100:
            raise GameError('統治度已滿。')
        workforce.require(state,industry.pool(state),city.id,size)
        fiscal.require_funding(state,city,dict(workers=size,turns=3,gold=0,grain=0),mine=False)
        command_books.spend(state,city,'strategy')
        row['project'] = dict(workers=size,left=3)
        fiscal.deposit(state, city, row['project'], size)
    elif action=='cancel_repair':
        strategy.check_keys(data)
        strategy.check(bool(row['project']))
        command_books.spend(state,city,'strategy')
        fiscal.refund(city, row['project'])
        row['project'] = {}
    elif action=='census':
        strategy.check_keys(data)
        available = discretionary(state,city,row) if fiscal.enabled(state) else safe_cash(state,city)
        if not row.get('hidden') or row['census'] or available<CENSUS:
            raise GameError('清戶須有失籍人口、未在清查且留俸後尚有二十金。')
        if eligible is None:
            eligible = specialists.available(game,state,city.owner)
        chief = specialists.assigned(domestic.appointments(state,city.owner),'people',eligible)
        clerks = state.extension.get('civil_staff',{}).get('people',{})
        if chief is None or not any(i in clerks and i!=chief and i in eligible for i in city.roster.officer_ids):
            raise GameError('清戶須有人事官或民政官及另一名在城文吏。')
        command_books.spend(state,city,'strategy')
        city.gold -= CENSUS
        row['census'] = True
    else:
        strategy.check_keys(data,'event','adopt')
        key, adopt = data['event'],data['adopt']
        strategy.check(type(key) is str and type(adopt) is bool and key in EDICTS
                       and row.get('edicts',{}).get(key)=='open' and eligible_event(state,city,key))
        decide(state,city,row,key,adopt)


def eligible_event(state,city,key):
    seat, owner, start, end, _ = EDICTS[key]
    return city.id==seat and city.owner==owner and start<=(state.year,state.month)<=end


def decide(state,city,row,key,adopt):
    if adopt:
        command_books.spend(state,city,'strategy')
        p = row['policy']
        if key=='hebei':
            p['land'] = min(p['land'],100)
        elif key=='survey':
            p['relief'] = True
        elif key=='salt':
            p['service'] = 0
        else:
            p.update(land=min(100,p['land']),household=min(100,p['household']),
                     service=min(2,p['service']))
        if p['service']!=8:
            row['mobilized'] = 0
        if max(p['land'],p['household'])<=100:
            row['war'] = 0
    row['edicts'][key] = 'adopted' if adopt else 'declined'


def events(game,state):
    """Only at opening or the month boundary. Never replay a missed window."""
    accounts = state.extension['taxation']['cities']
    for key,(seat,owner,start,end,title) in EDICTS.items():
        if seat not in accounts:
            continue
        city = state.cities[seat]
        book = accounts[seat]['edicts']
        if not eligible_event(state,city,key):
            if book.get(key)=='open':
                book[key] = 'expired'
            continue
        if key not in book:
            book[key] = 'open'
            if game and state.player in (owner,'observer'):
                game._note(state,title+'，可至軍議賦役查閱。')


def proceeds(state,city,good,cash):
    if (state.extension.get('taxation',{}).get('stage')==5 and city.owner=='shu'
            and city.id=='shujun' and (good in mining.SALTS or good=='brocade')):
        row = state.extension['taxation']['cities'][city.id]
        if row['edicts'].get('salt')=='adopted':
            row['sales'] += cash


def shift(state,city,row,allocation):
    """One origin, one shift. Transport is already deployed and takes priority.
    A stranded team accrues unpaid wages. Local construction cannot run on credit.
    """
    if row['shift'].get('turn')==state.turn:
        raise ValueError('Repeated labor shift')
    jobs = allocation['jobs']
    population = allocation['population']
    limit = listed(row,population)*row['policy']['service']//100
    if row['policy']['relief'] and row['last'].get('level',0)>=3:
        limit = 0
    grain = city.grain
    if fiscal.enabled(state):
        due = payroll.monthly_due(state,city)
        cash = max(0,city.gold-fiscal.MONTHS*due['gold'])
        grain -= fiscal.MONTHS*due['grain']
    else:
        cash = safe_cash(state,city)
    previous = min(cash,row['unpaid'])
    cash -= previous
    row['unpaid'] -= previous
    carriers = sum(jobs.get(role,0) for role in ('carriers','porters','drovers'))
    total = demand = carriers
    local = 0

    prepaid = fiscal.revised(state)
    released = 0

    def assign(size, ready, job):
        nonlocal total, demand, local, released
        demand += size
        if not ready or (not prepaid and total+size>limit+cash*50):
            return False
        if prepaid:
            released += fiscal.release(job, size)
        total += size
        local += size
        return True

    project = row['project']
    if project and assign(project['workers'],jobs.get('civic')==project['workers'], project):
        project['left'] -= 1
        if not project['left']:
            h = residents(state,city.id)
            h['governance'] = min(100,h['governance']+CREWS.index(project['workers'])+1)
            row['project'] = {}
    # Same site order, grain threshold and indivisible crews as mining.progress.
    for site,staffed in allocation['sites'].items():
        mine = industry.pool(state)['mining'][site]
        if 'left' in mine:
            plan = mining.project(site,mine['level'])
            ready = staffed and ('rations' in mine or grain>=500+plan['grain'])
            staffed = assign(plan['workers'],ready,mine)
            allocation['sites'][site] = staffed
            if staffed and 'rations' not in mine:
                grain -= plan['grain']
    drafted = min(total,limit)
    hired = total-drafted
    bill = (hired+49)//50
    # In-transit arrears cannot draw on the works account. The marginal
    # cost of local workers uses the existing combined rounding rule.
    priority = (max(0, carriers-limit)+49)//50 if prepaid else bill
    cost = previous + min(priority, cash) + (bill-priority)
    row['unpaid'] += max(0,priority-cash)
    city.gold += released-cost
    covered = min(cost,row.get('sales',0))
    if covered:
        row['sales'] -= covered
        row['grant'] += covered
    row['days'] += drafted*10
    row['shift'] = dict(turn=state.turn,limit=limit,transport=carriers,works=local,
                        demand=demand,short=demand-total,days=drafted*10,hired=hired,
                        wages=cost,arrears=row['unpaid'],covered=covered)


def close_turn(state,monthly):
    """After actual meals. Quotas and household dues have already closed."""
    pool = state.extension['taxation']
    for key,row in pool['cities'].items():
        if state.cities[key].owner=='neutral':
            continue
        meal = state.extension['food']['cities'][key]['meal']
        row['hungry'] += int(bool(meal.get('missing')))
        if not monthly:
            continue
        h = residents(state,key)
        pop = h['population']
        roll = listed(row,pop)
        q = row['last']
        high = max(q.get('land',0),q.get('household',0))>100
        record = dict(month=pool['month'],listed=roll,days=row['days'],hungry=row['hungry'],
                      due=q.get('due',0),heavy=row['days']*1000>1200*roll,
                      extra=high,owing=bool(row['debt']),lost=0,penalty=0)
        history = row['history']
        history.append(record)
        del history[:-3]
        row.update(days=0,hungry=0)
        if pool['stage']<4:
            continue
        hidden = min(pop,row['hidden'])
        if (len(history)>=2 and history[-2]['month']==record['month']-1
                and all(r['heavy'] for r in history[-2:])):
            if (high or row['debt']) and not record['hungry'] and h['governance']>30:
                h['governance'] -= 1
                record['penalty'] = 1
            if len(history)==3 and history[0]['month']==record['month']-2 and history[0]['heavy']:
                record['lost'] = roll//200
        recover = roll//400 if not (record['heavy'] or high or row['debt'] or record['hungry']) else 0
        if row['census']:
            recover += max(1,pop//100)
        row['restored'] = min(hidden,recover)
        row.update(hidden=hidden+record['lost']-row['restored'],census=False)


def plan(game,state):
    """Closing AI pass, after grain relief and industry. At most one order per realm."""
    from . import city_economy, strategic_granary, taxation
    if state.day!=21:
        return
    pool = state.extension['taxation']
    if pool['planned']>=state.turn:
        return
    pool['planned'] = state.turn
    # The preceding campaigns can have changed owners. Do not act on old books.
    candidates = []
    for key,row in pool['cities'].items():
        city = state.cities[key]
        if city.owner in ('neutral',state.player) or row['owner']!=city.owner:
            continue
        event = next((k for k,v in row['edicts'].items() if v=='open' and eligible_event(state,city,k)),None)
        if (event or row['debt'] or row['hidden'] or strained(row) or row['unpaid']
                or row['last'].get('level',0)>=2 or row['hungry'] or row['shift'].get('short')):
            candidates.append((key,event))
    if not candidates:
        return
    garrison = city_economy.garrison_grain(game,state)
    with strategic_granary.quote_commitments(state):
        free = {k:strategic_granary.available(state,state.cities[k]) for k,_ in candidates}
    # Only census orders need a roster. No command in this pass moves or
    # employs an officer, so one index is valid through the end of this pass.
    staff = {}
    if any(pool['cities'][k]['hidden'] for k,_ in candidates):
        from . import domestic
        away = domestic._away_officers(game,state)
        for c in state.cities.values():
            staff.setdefault(c.owner,set()).update(c.roster.officer_ids)
        staff = {owner:domestic._available(state,owner,ids,away) for owner,ids in staff.items()}
    used = set()
    for key,event in sorted(candidates,key=lambda pair:(not pair[1],pair[0])):
        city = state.cities[key]
        delegated = fiscal.enabled(state,2)
        spare = command_books.remaining(state,city.owner)>=2 if delegated else command_books.can_spend(state,city.owner)
        if city.owner in used or (not delegated and not spare):
            continue
        row = pool['cities'][key]
        mouth = city_economy.civilian_grain(residents(state,key)['population'],
                    city_economy.town_level(game,state,key),state=state)
        safe = free[key]>=mouth+garrison.get(key,0)
        budget = discretionary(state,city,row)
        p = row['policy'].copy()
        if event and spare:
            # This is a local order. No off-book grant or borrowing for relief.
            if event in ('salt','hebei') and (not safe or budget<20):
                continue
            decide(state,city,row,event,True)
        elif spare and row['hidden'] and safe and budget>=CENSUS and not strained(row) and not row['census']:
            try:
                order(game,state,city,row,dict(action='census',city=key),eligible=staff[city.owner])
            except GameError:
                continue
        else:
            if row['debt'] or strained(row) or not safe or row['hungry']:
                p.update(land=min(100,p['land']),household=min(100,p['household']))
            fee = (row['shift'].get('demand',0)+49)//50
            if strained(row) or row['last'].get('level',0)>=2:
                p.update(relief=True,service=0 if budget>=fee*3 else min(p['service'],2))
            elif row['shift'].get('short') and not row['debt'] and p['service']==0:
                p['service'] = 2
            if p==row['policy']:
                continue
            routine = delegated and p['service']<=row['policy']['service']
            if not routine and not spare:
                continue
            taxation.order(game,state,city,dict(action='levy',scope='city',city=key,policy=p),routine=routine)
        used.add(city.owner)


def validate(state,key,row,stage,check,now):
    nat = industry.natural
    s = row['shift']
    check(nat(row['mobilized'],0,3) and bool(row['mobilized'])==(row['policy']['service']==8))
    check(type(s) is dict and nat(row['days']) and row['days']%10==0
          and nat(row['hungry'],0,2) and nat(row['unpaid']))
    if s:
        check(set(s)==set('turn limit transport works demand short days hired wages arrears covered'.split())
              and all(nat(n) for n in s.values()) and s['turn']==state.turn-1
              and s['days']==min(s['limit'],s['transport']+s['works'])*10
              and s['hired']+s['days']//10==s['transport']+s['works']==s['demand']-s['short']
              and s['covered']<=s['wages'] and s['arrears']==row['unpaid'])
    project = row['project']
    check(type(project) is dict and (not project or (set(project)-{'deposit'}=={'workers','left'}
          and nat(project['workers']) and project['workers'] in CREWS and nat(project['left'],1,3)
          and fiscal.valid_deposit(state,project,True,project['workers']))))
    history = row['history']
    check(type(history) is list and len(history)<=3)
    for i,r in enumerate(history):
        check(type(r) is dict and set(r)==set('month listed days hungry due heavy extra owing lost penalty'.split())
              and all(type(n) is bool if k in ('heavy','extra','owing') else nat(n) for k,n in r.items())
              and r['heavy']==(r['days']*1000>1200*r['listed']) and r['hungry']<=3
              and r['days']%10==0 and r['penalty']<=1 and r['lost']<=r['listed']//200
              and r['month']<=now and (not i or r['month']>history[i-1]['month']))
    if stage>=4:
        check(nat(row['hidden'],0,residents(state,key)['population']) and nat(row['restored'])
              and type(row['census']) is bool)
    if stage==5:
        check(nat(row['sales']) and nat(row['grant']) and type(row['edicts']) is dict
              and (not (row['sales'] or row['grant']) or
                   (key=='shujun' and row['edicts'].get('salt')=='adopted'))
              and all(k in EDICTS and EDICTS[k][0]==key and EDICTS[k][2]<=(state.year,state.month)
                      and v in ('open','adopted','declined','expired') for k,v in row['edicts'].items()))
