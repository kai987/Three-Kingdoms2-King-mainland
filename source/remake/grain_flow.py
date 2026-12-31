"""Local household use, finite emergency purchases and seasonal grain orders."""
from . import grain_rotation
from collections import Counter

from . import (operations, agriculture, cattle_routes, city_economy, facilities, fiscal, grain_market,
               grain_security, industry, merchandise, payroll, public_granary, strategic_granary, winter_supply, workforce)

# Lowered only in independent observation processes to isolate cumulative changes.
PHASE = 3
WINTER = (12, 1, 2)
PREPARE = (9, 10, 11)
CREDIT_MONTHS = 1
UNIT = 100  # One existing merchandise batch.
FIELDS = ('private', 'procured', 'cost', 'borrowed', 'processed', 'sold', 'earned',
          'repaid', 'sent', 'ordered', 'freight', 'due', 'fraction', 'month')


def enabled(state):
    return state.extension.get(fiscal.FIELD) in (3, 4)


def receipt(state, old=None):
    row = dict.fromkeys(FIELDS, 0)
    if grain_security.enabled(state):
        row.update(dict.fromkeys(grain_security.FIELDS, 0))
    row['month'] = state.year*12+state.month
    if old:
        # Local merchants retain their receivable on a change of ruler.
        row['due'] = old.get('flow', {}).get('due', 0)
    return row


def valid(state, row):
    secure = grain_security.enabled(state)
    fields = FIELDS + grain_security.FIELDS if secure else FIELDS
    return (type(row) is dict and row.keys() == set(fields)
            and all(type(n) is int and n >= 0 for n in row.values())
            and row['month'] == state.year*12+state.month
            and row['sold'] <= row['processed'] and row['fraction'] < 1000
            and row['borrowed'] <= row['due']+row['repaid']
            and (not secure or (row['debtAid'] <= row['repaid'] and row['payAid'] <= row['payCost']
                 and bool(row['payCost']) == bool(row['payGrain'])))
            and row['sent'] in (0,100,200,300) and row['ordered'] in (0,100,200,300))


def cover(game, state, city, missing, civilian):
    """After private relief, before starvation. Deduct only what this meal needs."""
    account = state.extension['taxation']['cities'][city.id]
    row = account['flow']
    stock = grain_market.row(state,city.id)
    private = min(missing,civilian,stock['stock'])
    if private:
        grain_market.transfer(state,city.id,'buy',private,channel='household')
    public = min(missing-private,stock['stock'])
    if public:
        town = city_economy.town_level(game,state,city.id)
        price = facilities.market_rate(game,town,'buy',state.month,state=state,city=city.id)
        batch = facilities._rule(game,'trade_batch_grain')
        cash = max(0,city.gold-fiscal.floors(state,city)[0])
        credit = 0
        if (winter_supply.enabled(state) and state.month in (11, *WINTER)
                and operations.allowed(state,city,'grain')):
            credit = winter_supply.credit(state, city, stock, price, batch, row['due'])
        elif state.month in WINTER:
            limit = (CREDIT_MONTHS*stock['monthly_supply']*price+batch-1)//batch
            credit = max(0,limit-row['due'])
        if (state.month in WINTER and state.extension.get('civic_affairs', {}).get('relief')
                and city.owner != state.player and operations.allowed(state, city, 'grain')):
            # An actual missed meal may draw on months two and three of the
            # cash buffer. Keep committed wages and one full payroll untouched.
            cost = (public * price + batch - 1) // batch
            if cost > cash + credit:
                from . import city_revenue
                keep = fiscal.commitments(state, city)[0] + payroll.monthly_due(state, city)['gold']
                if city.gold < keep + cost - credit:
                    gap = cost - credit - max(0, city.gold - keep)
                    row['raised'] += city_revenue.fund_shortfall(state, city, gap)
                cash = max(cash, city.gold - keep)
        # General-market relief follows normal assistance. Extend the same
        # local line outside winter only when this meal would still be short.
        if (public*price > (cash+credit)*batch and state.month not in (11, *WINTER)
                and 'market' in (industry.pool(state) or {}) and grain_security.enabled(state)
                and operations.allowed(state, city, 'grain')):
            from . import city_revenue
            credit = winter_supply.credit(state, city, stock, price, batch, row['due'])
            cost = (public*price+batch-1)//batch
            if cost > cash+credit:
                raised = city_revenue.fund_shortfall(state, city, cost-cash-credit)
                row['raised'] += raised
                cash = max(0, city.gold-fiscal.floors(state,city)[0])
        public = min(public,(cash+credit)*batch//price)
        if public:
            cost = (public*price+batch-1)//batch
            advance = max(0,cost-cash)
            grain_market.transfer(state,city.id,'buy',public,gold=cost,rate=price,channel='grain_relief')
            city.gold -= cost-advance
            row['due'] += advance
            row['borrowed'] += advance
            row['cost'] += cost-advance
    row['private'] += private
    row['procured'] += public
    meal = state.extension['food']['cities'][city.id]['meal']
    meal['missing'] -= private+public
    meal['grain'] += private+public
    return private+public


def retail(game,state,city,account,small,available):
    """Milling and brewing draw on finite private stock. Replace at most actual sales."""
    row = account['flow']
    market = grain_market.row(state,city.id)
    mouths = account['last'].get('mouths',0)
    protect = market['monthly_supply']
    if (winter_supply.enabled(state) and state.month in PREPARE + WINTER
            and city.grain < 3 * protect and operations.allowed(state, city, 'grain')):
        protect *= 3
    if ((industry.pool(state) or {}).get('market', {}).get('version') == 2
            and operations.allowed(state, city, 'grain')):
        need = state.extension['food']['cities'][city.id]['meal'].get('need', 0)
        protect = max(protect, (12 if state.month in PREPARE + WINTER else 6) * need - city.grain)
    demand = min(mouths//(6 if small else 10),max(0,market['stock']-protect))
    if demand:
        grain_market.transfer(state,city.id,'buy',demand,channel='processing')
        row['processed'] = demand
    qty = min(available,demand)
    if qty:
        town = city_economy.town_level(game,state,city.id)
        rate = facilities.market_rate(game,town,'sell',state.month,state=state,city=city.id)
        batch = facilities._rule(game,'trade_batch_grain')
        rate = grain_rotation.discount(state, city, rate)
        income,fraction = divmod(qty*rate+row['fraction'],batch)
        grain_market.transfer(state,city.id,'sell',qty,gold=income,rate=rate,channel='local_surplus')
        city.grain -= qty
        city.gold += income
        row.update(sold=qty,earned=income,fraction=fraction)
    return available-qty


def automatic(state,city,p):
    return operations.allowed(state,city,'grain')


def balance(game,state):
    """Once per new month after payroll. Rebuild only for the new treasury snapshot."""
    p = industry.pool(state)
    accounts = state.extension['taxation']['cities']
    counts = Counter(c.owner for c in state.cities.values() if c.owner!='neutral')
    early = grain_security.enabled(state, 3)
    season = state.month in PREPARE + WINTER or (early and state.month in (7, 8))
    advance = winter_supply.enabled(state)
    month = state.year*12+state.month
    fronts = winter_supply.threatened(state) if grain_rotation.ledger(state) else ()
    sellers, buyers = {}, {}
    with strategic_granary.quote_commitments(state):
        for key,city in state.cities.items():
            account = accounts[key]
            row = account['flow']
            if row['month'] >= month:
                continue
            row.update(month=month,processed=0,sold=0,earned=0,repaid=0,sent=0,ordered=0,freight=0)
            if city.owner=='neutral':
                continue
            due = payroll.monthly_due(state,city)
            gold,work = fiscal.commitments(state,city)
            cash = max(0,city.gold-gold-fiscal.MONTHS*due['gold'])
            paid = min(cash,row['due'])
            city.gold -= paid
            row['due'] -= paid
            row['repaid'] = paid + row.get('debtAid', 0)
            cash -= paid
            meal = state.extension['food']['cities'][key]['meal']
            monthly = 3*meal.get('need',0)+due['grain']
            delegated = automatic(state,city,p)
            small = counts[city.owner]<=2
            available = 0
            free = strategic_granary.available(state,city)-work
            if (delegated and not (row['due'] or account['debt'] or meal.get('missing') or
                    account['hungry'] or account['history'] and account['history'][-1]['hungry'])):
                available = max(0,free-500-12*monthly)
            if grain_rotation.ledger(state):
                mode = grain_rotation.policy(state, key)
                if mode == 'manual':
                    delegated = False
                    available = 0
                elif mode == 'reserve' or key in fronts:
                    available = min(available, max(0,free-500-(36 if key in fronts else 24)*monthly))
            available = retail(game,state,city,account,small,available if PHASE>=2 else 0)
            if not delegated or not (season or advance) or PHASE<2:
                continue
            if available>=UNIT:
                sellers[key] = min(3,available//UNIT)
            elif early or (cash>0 and not row['due']):
                gap = (grain_security.target(state.month, monthly, free) if early else
                       (3 if state.month in PREPARE else 2)*monthly-max(0,free))
                if advance:
                    gap = winter_supply.demand(state.month, monthly, free, city.grain, gap if season else 0)
                if gap>=UNIT:
                    buyers[key] = (gap,monthly,0 if row['due'] else cash)
    if sellers and buyers:
        dispatch(game,state,p,counts,sellers,buyers)


def dispatch(game,state,p,counts,sellers,buyers):
    """One offer per city on each side. Use the dated freight network and actual orders."""
    holds = industry.incoming(p)
    advance = winter_supply.enabled(state)
    seats = None if advance else public_granary.headquarters(game,state)
    pending = {k for (k,g),n in holds.items() if g=='grain' and n}
    pending.update(r['target'] for r in state.extension.get('logistics',{}).get('convoys',())
                   if r['status']=='outbound' and not r['delivery_done'] and r['cargo']['grain'])
    batch = workforce.index(state,p)
    accounts = state.extension['taxation']['cities']
    booked = Counter()
    allowances = {}
    subsidize = grain_security.enabled(state, 3)
    # Cache graph and per-target searches only across disjoint bookings.
    with agriculture.reading_duty(game,state):
        if advance:
            from . import grain_delivery
            # Includes convoys, escorts, return exclusions and quay reservations.
            snapshot = grain_delivery.snapshot(game, state, p)
        for key in sorted(buyers,key=lambda k:(-buyers[k][0]/max(1,buyers[k][1]),k)):
            b = state.cities[key]
            if booked[b.owner] >= (2 if advance else 1) or (key in pending and not advance):
                continue
            gap,_,cash = buyers[key]
            if advance:
                ledger = snapshot(b)
                gap -= ledger['incoming'] + ledger['waiting']
                slots = min(gap, ledger['room']) // UNIT
            else:
                slots = min(gap,public_granary.room(game,state,b,seats))//UNIT
            if slots <= 0:
                continue
            net = merchandise.graph(game,state,b.owner,'grain')
            origins = cattle_routes.search(game,state,key,net)
            choices = []
            for source in origins.keys() & sellers.keys():
                a = state.cities[source]
                if source in pending or (a.owner==b.owner and PHASE<3):
                    continue
                if a.owner!=b.owner and counts[a.owner]>2:
                    continue
                amount = min(slots,sellers[source],merchandise.quota(p,a,b.owner,'grain'))
                if not amount:
                    continue
                bids = merchandise.quotes(game,state,p,b,a,'grain',amount,holds,barter=False,batch=batch)
                for bid in bids:
                    cost = bid['cash']+bid['fee']+5
                    if bid['days'] > 60:
                        continue
                    if cost > cash:
                        if not subsidize or a.owner != b.owner:
                            continue
                        if source not in allowances:
                            allowances[source] = max(0, a.gold - fiscal.floors(state, a, 100)[0])
                        if cost - cash > allowances[source]:
                            continue
                    age_rank = grain_rotation.discount(state,a,100) if grain_rotation.ledger(state) else 100
                    choices.append(((a.owner!=b.owner,bid['days'],cost,age_rank,-amount,source),bid))
            if not choices:
                continue
            bid = min(choices,key=lambda pair:pair[0])[1]
            source = bid['source']
            aid = max(0, bid['fee'] + 5 - cash)
            if aid:
                # The supplier pays the shortfall straight to the carrier.
                accounts[source]['flow']['freightSent'] = aid
                accounts[key]['flow']['freightAid'] = aid
            merchandise.dispatch(state,p,bid,escort=True,routine_batch=batch,freight_grant=aid)
            pending.update((key,source))
            booked[b.owner] += 1
            accounts[source]['flow']['sent'] = UNIT*bid['amount']
            accounts[key]['flow'].update(ordered=UNIT*bid['amount'],freight=bid['fee']+5)
