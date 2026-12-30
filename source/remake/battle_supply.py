"""Real, deterministic provisions carried from a march into its battle.

The original game's exhausted provisions cause withdrawal. The exact ration
formula is an author adaptation: reuse the campaign's daily march formula,
including its fractional ration credit, rather than introduce a second rate.
Reading/quoting a battle never loads provisions or advances randomness.
"""
from . import grain_rotation
from . import public_granary, winter_supply
from . import army_ration_budget, logistics_rules, route_observation
from .errors import GameError
from .march_supply import denominator, OFFICER_UNITS, LIMIT, estimate, ration_units, WEIGHTED_SCHEMA as MARCH_SCHEMA
from .officers import BATTLE_OFFICERS_PER_SIDE, MAX_BATTLE_PARTICIPANTS, OFFICER_TROOP_CAP

SCHEMA = 'tk2-battle-supply-v1'
EXACT_SCHEMA = 'tk2-battle-supply-v2'
BUDGET_DAYS = 30
MAX_BATTLE_DAILY_UNITS = MAX_BATTLE_PARTICIPANTS * (OFFICER_TROOP_CAP + OFFICER_UNITS)
COALITION_LIMIT = BATTLE_OFFICERS_PER_SIDE * (LIMIT + 1) - 1
SIDES = ('attackers', 'defenders')
_SIDE_FIELDS = {'owner', 'origin', 'loaded', 'initial_credit', 'received', 'consumed',
                'remaining', 'credit_units', 'journal'}


def rules():
    return dict(schema=SCHEMA, budget_days=BUDGET_DAYS, denominator=denominator(),
                officer_units=OFFICER_UNITS, limit=LIMIT, shortage='withdraw')


def credit_scale(supply):
    return logistics_rules.RATION_SCALE if supply and supply['schema'] == EXACT_SCHEMA else 1


def departure_quote(state, ids, route_quote, *, game=None, battle_grain=None, stock=None):
    """Quote attack loading after segment food, without spending or RNG.

    The caller validates the deployment and route. Transfers do not call this
    function and continue to load only the existing segment budget.
    """
    source = state.cities[route_quote['path'][0]]
    budget = army_ration_budget.segment(game, state, route_quote, source.owner)
    units = ration_units(state, ids)
    if budget is not None:
        from . import staging_supply
        stock = staging_supply.available(state, source) if stock is None else stock
        divisor = denominator() * logistics_rules.RATION_SCALE
        march = budget.need(units, divisor, insurance=False)
    else:
        stock = source.grain
        march = estimate(state, ids, route_quote, game=game)
    maximum = max(0, min(LIMIT - march, stock - march))
    default = min((units * BUDGET_DAYS + denominator() - 1) // denominator(), maximum)
    selected = default if battle_grain is None else battle_grain
    if type(selected) is not int or not 0 <= selected <= maximum:
        raise GameError('戰鬥備糧超出可用兵糧或上限。')
    if budget is not None:
        march = budget.load(units, divisor, min(stock, LIMIT) - selected)
    return dict(march_grain=march, battle_grain=selected, battle_grain_default=default,
                battle_grain_max=maximum, battle_daily_units=units,
                battle_days_budget=BUDGET_DAYS, total_grain=march + selected,
                available_grain=stock)


def daily_units(battle, side):
    active = [unit for unit in battle[side] if unit['troops'] > 0]
    return sum(unit['troops'] for unit in active) + OFFICER_UNITS * len(active)


def _new_side(state, battle, side, march_supply=None, *, factor=1):
    origin = battle['source' if side == 'attackers' else 'target']
    owner = battle['attacker' if side == 'attackers' else 'defender']
    city = state.cities[origin]
    if march_supply is not None:
        loaded, credit = march_supply['remaining'], march_supply['credit_units']
        if march_supply.get('schema') != MARCH_SCHEMA:
            credit *= factor
    else:
        wanted = (daily_units(battle, side) * BUDGET_DAYS + denominator() - 1) // denominator()
        loaded = min(city.grain, wanted) if city.owner == owner else 0
        if side == 'defenders' and loaded and winter_supply.enabled(state, 3):
            loaded = winter_supply.defend(state, city, loaded, daily_units(battle, side), denominator())
        credit = 0
        grain_rotation.load(state, 'battle:'+side, city, loaded,
                            'expedition' if side == 'attackers' else 'fifo')
        city.grain -= loaded
    return dict(owner=owner, origin=origin, loaded=loaded, initial_credit=credit,
                received=0, consumed=0, remaining=loaded,
                credit_units=credit, journal=[])


def initialize(state, battle, *, march_supply=None):
    """Load a new battle once; arrival passes its already paid march balance."""
    if 'supply' in battle['extended']:
        return battle['extended']['supply']
    schema = EXACT_SCHEMA if logistics_rules.version(state) == logistics_rules.CURRENT else SCHEMA
    result = dict(schema=schema, started_round=battle['round'], days=0, settlement=None)
    result['sides'] = {side: _new_side(state, battle, side,
        march_supply if side == 'attackers' else None, factor=credit_scale(result)) for side in SIDES}
    battle['extended']['supply'] = result
    return result


def ensure(state, battle):
    """Lazy, real-stock bootstrap for a legacy battle's next actual command."""
    return initialize(state, battle)


def _peek(state, battle, side):
    supply = battle['extended'].get('supply')
    if supply is not None:
        return supply['sides'][side]
    # Legacy previews report their present real loading limit, never debit it.
    city = state.cities[battle['source' if side == 'attackers' else 'target']]
    owner = battle['attacker' if side == 'attackers' else 'defender']
    grain = min(city.grain, (daily_units(battle, side) * BUDGET_DAYS + denominator() - 1) // denominator()) if city.owner == owner else 0
    return dict(remaining=grain, credit_units=0, consumed=0, received=0)


def available(state, battle, side):
    return _peek(state, battle, side)['remaining']


def burned(row):
    """Destruction is derived from receipts, never a second saved counter."""
    return sum(receipt['grain'] for receipt in row.get('journal', []) if receipt.get('kind') == 'fire')


def view(state, battle):
    if battle is None:
        return None
    supply = battle['extended'].get('supply')
    factor = credit_scale(supply)
    divisor = denominator() * factor
    result = dict(schema=supply['schema'] if supply else SCHEMA, initialized=supply is not None,
                  days=supply['days'] if supply else 0, budget_days=BUDGET_DAYS, sides={})
    for side in SIDES:
        row, units = _peek(state, battle, side), daily_units(battle, side)
        result['sides'][side] = dict(initialized=supply is not None,
            grain=row['remaining'] if supply else None,
            available_grain=row['remaining'], daily_units=units,
            daily_grain=max(0, (units*factor-row['credit_units']+divisor-1)//divisor),
            days_supported=((row['remaining']*divisor+row['credit_units'])//(units*factor) if units else 0),
            consumed=row['consumed'], received=row['received'], burned=burned(row),
            days=supply['days'] if supply else 0)
    return result


def pool_limit(battle, side):
    return COALITION_LIMIT if side == 'attackers' and battle['extended'].get('coalition') else LIMIT


def receive(state, battle, side, grain, *, contributor=None, kind='market'):
    supply = ensure(state, battle)
    row = supply['sides'][side]
    contributions = battle['extended'].get('coalition', {}).get('provisions') if side == 'attackers' else None
    if (type(grain) is not int or grain < 0 or row['remaining'] + grain > pool_limit(battle, side)
            or (contributor is not None if contributions is None else contributor not in contributions)):
        raise ValueError('Invalid battlefield ration delivery')
    if grain:
        row['remaining'] += grain
        row['received'] += grain
        _receipt(row, kind, supply['days'], grain, contributor=contributor)


def receive_reinforcements(state, battle, side, grain, owner, *, credit=0):
    supply = ensure(state, battle)
    row = supply['sides'][side]
    coalition = battle['extended'].get('coalition') if side == 'attackers' else None
    contributor = (owner if owner in coalition['provisions'] else battle['attacker']) if coalition else None
    room = pool_limit(battle, side) - row['remaining']
    divisor = denominator() * credit_scale(supply)
    if credit and grain + (row['credit_units'] + credit)//divisor <= room:
        whole, row['credit_units'] = divmod(row['credit_units'] + credit, divisor)
        if whole and grain_rotation.ledger(state):
            key = 'battle:'+side
            lots = grain_rotation.ledger(state)['loads'].get(key)
            date, kind = lots[0][:2] if lots else (grain_rotation.month(state), 0)
            grain_rotation.pack(state, key, [(date, kind, whole)])
        row['remaining'] += grain + whole
        row['received'] += grain + whole
        receipt = dict(kind='reinforcement', day=supply['days'], grain=grain, credit=credit)
        if contributor is not None:
            receipt['contributor'] = contributor
        row['journal'].append(receipt)
    else:
        receive(state, battle, side, min(grain, room), contributor=contributor, kind='reinforcement')


def destroy(state, battle, side, amount):
    """Saturating fire loss against real carried bags; eaten credit survives."""
    if side not in SIDES or type(amount) is not int or not 0 <= amount <= pool_limit(battle, side):
        raise ValueError('Invalid battlefield ration destruction')
    supply = ensure(state, battle)
    if supply['settlement'] is not None:
        raise ValueError('Battle provisions are already settled')
    row = supply['sides'][side]
    actual = min(row['remaining'], amount)
    if actual:
        row['remaining'] -= actual
        _receipt(row, 'fire', supply['days'], actual)
    return actual


def _receipt(row, kind, day, grain, *, contributor=None):
    last = row['journal'][-1] if row['journal'] else None
    if last and 'credit' not in last and last['kind'] == kind and last['day'] == day and last.get('contributor') == contributor:
        last['grain'] += grain
    else:
        receipt = dict(kind=kind, day=day, grain=grain)
        if contributor is not None:
            receipt['contributor'] = contributor
        row['journal'].append(receipt)


def end_day(game, state, battle):
    """Charge both armies exactly once after both sides complete a day."""
    supply = ensure(state, battle)
    # The tactical round is advanced first; re-entry cannot double-charge it.
    day = battle['round'] - supply['started_round']
    if day <= supply['days']:
        return None
    if day != supply['days'] + 1 or supply['settlement'] is not None:
        raise ValueError('Battle provision day sequence')
    supply['days'] = day
    factor = credit_scale(supply)
    divisor = denominator() * factor
    shortages = {}
    for side in SIDES:
        row, units = supply['sides'][side], daily_units(battle, side)
        charge = units * factor
        needed = max(0, charge-row['credit_units'])
        used = min(row['remaining'], (needed+divisor-1)//divisor)
        nutrition = row['credit_units']+used*divisor
        missing = max(0, charge-nutrition)
        row['remaining'] -= used
        row['consumed'] += used
        row['credit_units'] = max(0, nutrition-charge)
        row['journal'].append(dict(kind='meal', day=day, units=units, used=used, missing=missing))
        if missing:
            shortages[side] = logistics_rules.ceil_div(missing, factor)
    battle['log'].append('戰鬥第%d日耗糧：攻方%d，守方%d。' % (
        day, supply['sides']['attackers']['journal'][-1]['used'],
        supply['sides']['defenders']['journal'][-1]['used']))
    if shortages:
        # Simultaneous shortage cannot grant the attacker an unearned city.
        side = 'attackers' if 'attackers' in shortages else 'defenders'
        battle['extended']['withdrawn'] = side
        battle['extended']['duel'] = None
        battle['extended'].pop('siege', None)
        battle['outcome'] = 'retreat' if side == 'attackers' else 'victory'
        state.phase = 'result'
        battle['log'].append('攻方兵糧不足，撤退。' if side == 'attackers' else '守方兵糧不足，撤退。')
        if state.player in (battle['attacker'], battle['defender']):
            game._emit_event(state, 'battle_supply_exhausted',
                city_ids=[battle['source'], battle['target']],
                factions=[battle['attacker'], battle['defender']], details=dict(
                    battle_id=battle['id'], side=side, days=day,
                    grain=supply['sides'][side]['remaining'],
                    daily_grain=(daily_units(battle, side)+denominator()-1)//denominator(),
                    missing_units=shortages[side], outcome=battle['outcome']))
    return shortages


def _return_city(state, battle, side):
    """Find a real post-settlement home; never refund a captured origin."""
    owner = battle['attacker' if side == 'attackers' else 'defender']
    origin = state.cities[battle['source' if side == 'attackers' else 'target']]
    living = {unit['id'] for unit in battle[side] if unit['troops'] > 0
              and state.officers[unit['id']].faction_id == owner}
    homes = [city for city in state.cities.values() if city.owner == owner
             and living.intersection(city.roster.officer_ids)]
    if origin in homes:
        return origin
    return sorted(homes, key=lambda city: city.id)[0] if homes else None


def _recalled(state, battle, owner):
    from . import runan_campaign
    origins = battle['extended'].get('runan_columns', {})
    return [u['id'] for u in battle['attackers'] if str(u['id']) in origins
            and state.officers[u['id']].faction_id == owner
            and runan_campaign.displaced(state, owner, origins[str(u['id'])])]


def _settle_coalition_grain(game,state,battle,row,winner_city,returns):
    """Allocate remaining grain by each faction's contribution to the shared pool."""
    contributions = dict(battle['extended']['coalition']['provisions'])
    primary = battle['attacker']
    ally = next(owner for owner in contributions if owner != primary)
    for receipt in row['journal']:
        if receipt['kind'] in ('market', 'reinforcement'):
            contributions[receipt['contributor']] += (receipt['grain'] * denominator()
                * credit_scale(battle['extended']['supply']) + receipt.get('credit',0))
    total = sum(contributions.values())
    ally_grain = row['remaining'] * contributions[ally] // total if total else 0
    ally_credit = row['credit_units'] * contributions[ally] // total if total else 0
    reports = []
    for owner, grain in ((primary, row['remaining'] - ally_grain), (ally, ally_grain)):
        recalled = _recalled(state, battle, owner)
        if recalled or credit_scale(battle['extended']['supply'])>1 and winner_city.owner!=owner:
            credit=ally_credit if owner==ally else row['credit_units']-ally_credit
            withdrawal=game._battle_withdrawal(state,battle,'attackers',grain,credit,owner=owner,
                                              detachment=recalled or None)
            if withdrawal is not None:
                reports.append(dict(withdrawal,owner=owner))
                continue
        officers = {unit['id'] for unit in battle['attackers']
                    if state.officers[unit['id']].alive and state.officers[unit['id']].faction_id == owner}
        homes = [city for city in state.cities.values() if city.owner == owner
                 and officers.intersection(city.roster.officer_ids)]
        preferred = (battle['target'],) if winner_city.owner == owner else tuple(returns.get(owner, ()))
        homes.sort(key=lambda city: (city.id not in preferred, city.id != battle['source'], city.id))
        destinations = homes or [winner_city]
        left = grain
        for city in destinations:
            stored = min(left, public_granary.room(game, state, city))
            grain_rotation.unload(state, 'battle:attackers', city, stored)
            city.grain += stored
            left -= stored
        reports.append(dict(side='attackers', owner=owner, city=destinations[0].id,
                            grain=grain, stored=grain-left, lost=left, credit_units=0))
    return reports


def settle(game, state, battle, *, coalition_returns=None, refuge_members=None):
    """Move each remaining grain once, after actual officer/city settlement."""
    supply = battle['extended'].get('supply')
    if supply is None:
        return []  # A historical missing ledger is never a refund entitlement.
    if supply['settlement'] is not None:
        return supply['settlement']
    winner = 'attackers' if battle['outcome'] == 'victory' else 'defenders'
    winner_city = state.cities[battle['target']]
    coalition = battle['extended'].get('coalition')
    winner_owner = winner_city.owner if coalition else battle['attacker' if winner == 'attackers' else 'defender']
    report = []
    for side in SIDES:
        row = supply['sides'][side]
        grain_rotation.unpack(state, 'battle:'+side, 0, remaining=row['remaining'])
        if side == 'attackers' and coalition:
            report.extend(_settle_coalition_grain(game,state,battle,row,winner_city,coalition_returns or {}))
            row['remaining'] = row['credit_units'] = 0
            continue
        if side == 'defenders' and refuge_members:
            grain = row['remaining']
            game._queue_runan_refuge(state, battle, refuge_members, grain, row['credit_units'])
            report.append(dict(side=side, city=None, grain=grain, stored=0, lost=0,
                               credit_units=row['credit_units'], in_transit=grain))
            row['remaining'] = row['credit_units'] = 0
            continue
        recalled = _recalled(state, battle, battle['attacker']) if side == 'attackers' else []
        if recalled:
            withdrawal = game._battle_withdrawal(state, battle, side, row['remaining'], row['credit_units'], detachment=recalled)
            if withdrawal is not None:
                report.append(withdrawal)
                row['remaining'] = row['credit_units'] = 0
                continue
        if (supply['schema']==EXACT_SCHEMA and
                (side=='attackers' and battle['outcome'] in ('retreat','defeat') or
                 side=='defenders' and battle['outcome']=='victory')):
            withdrawal=game._battle_withdrawal(state,battle,side,row['remaining'],row['credit_units'])
            if withdrawal is not None:
                report.append(withdrawal)
                row['remaining']=row['credit_units']=0
                continue
        city = _return_city(state, battle, side)
        # A routed force without a returning commander leaves its bags behind.
        if city is None and winner_city.owner == winner_owner:
            city = winner_city
        grain = row['remaining']
        stored = min(grain, public_granary.room(game, state, city)) if city is not None else 0
        if city is not None:
            grain_rotation.unload(state, 'battle:'+side, city, stored, close=True)
            city.grain += stored
        report.append(dict(side=side, city=city.id if city else None,
                           grain=grain, stored=stored, lost=grain-stored,
                           credit_units=row['credit_units']))
        row['remaining'] = row['credit_units'] = 0
    supply['settlement'] = report
    route_observation.battle_settlement(state,battle,report)
    game._note(state, '戰鬥餘糧結算：' + '；'.join(
        (game.faction_name(state, row['owner']) if 'owner' in row else
         ('攻方' if row['side'] == 'attackers' else '守方')) +
        (f'{row["in_transit"]}隨撤退隊' if 'in_transit' in row else f'{row["stored"]}入城、{row["lost"]}損失')
        for row in report) + '。')
    return report


def validate(state, battle):
    """Replay every receipt; old battles may lack a ledger until commanded."""
    supply = battle['extended'].get('supply')
    if supply is None:
        return
    def integer(value, low, high):
        if type(value) is not int or not low <= value <= high:
            raise ValueError('Battle provision quantity')
    if (not isinstance(supply, dict) or set(supply) != {'schema','started_round','days','sides','settlement'}
            or supply['schema'] != (EXACT_SCHEMA if logistics_rules.version(state) == logistics_rules.CURRENT else SCHEMA) or not isinstance(supply['sides'],dict)
            or set(supply['sides']) != set(SIDES)
            or supply['settlement'] is not None):
        raise ValueError('Battle provision fields')
    integer(supply['started_round'], 1, battle['round'])
    integer(supply['days'], 0, BUDGET_DAYS)
    if supply['days'] != battle['round']-supply['started_round']:
        raise ValueError('Battle provision clock')
    factor = credit_scale(supply)
    divisor = denominator() * factor
    shortages = {}
    for side in SIDES:
        row = supply['sides'][side]
        if not isinstance(row, dict) or set(row) != _SIDE_FIELDS:
            raise ValueError('Battle provision side fields')
        if (row['owner'] != battle['attacker' if side == 'attackers' else 'defender']
                or row['origin'] != battle['source' if side == 'attackers' else 'target']):
            raise ValueError('Battle provision owner')
        limit = pool_limit(battle, side)
        for field in ('loaded','remaining'):
            integer(row[field], 0, limit)
        for field in ('received','consumed'):
            integer(row[field], 0, LIMIT*4096)
        for field in ('initial_credit','credit_units'):
            integer(row[field], 0, divisor-1)
        if not isinstance(row['journal'], list) or len(row['journal']) > 4096:
            raise ValueError('Battle provision receipts')
        remaining, credit = row['loaded'], row['initial_credit']
        consumed = received = destroyed = days = 0
        for receipt in row['journal']:
            if not isinstance(receipt, dict):
                raise ValueError('Battle provision receipt')
            if receipt.get('kind') == 'meal':
                if set(receipt) != {'kind','day','units','used','missing'} or receipt['day'] != days+1:
                    raise ValueError('Battle provision meal clock')
                integer(receipt['day'],1,supply['days'])
                integer(receipt['units'], 0, MAX_BATTLE_DAILY_UNITS)
                charge = receipt['units'] * factor
                used = min(remaining, (max(0,charge-credit)+divisor-1)//divisor)
                nutrition = credit+used*divisor
                missing = max(0,charge-nutrition)
                if type(receipt['used']) is not int or receipt['used'] != used or type(receipt['missing']) is not int or receipt['missing'] != missing:
                    raise ValueError('Battle provision meal replay')
                if missing:
                    if receipt['day'] != supply['days']:
                        raise ValueError('Army remained after provision exhaustion')
                    shortages[side] = missing
                remaining -= used; consumed += used
                credit = max(0,nutrition-charge); days += 1
            else:
                fields = {'kind','day','grain'}
                if receipt.get('kind') == 'reinforcement' and 'credit' in receipt and factor > 1:
                    fields.add('credit')
                    integer(receipt['credit'], 1, divisor-1)
                if (receipt.get('kind') in ('market', 'reinforcement') and side == 'attackers'
                        and battle['extended'].get('coalition')):
                    fields.add('contributor')
                    contributor = receipt.get('contributor')
                    if not isinstance(contributor, str) or contributor not in battle['extended']['coalition']['provisions']:
                        raise ValueError('Battle provision contributor')
                if (set(receipt) != fields or receipt.get('kind') not in ('market', 'fire', 'reinforcement')
                        or receipt['day'] != days
                        or receipt['kind'] == 'reinforcement' and not battle['extended'].get('reinforcements', {}).get('joined')):
                    raise ValueError('Battle provision receipt clock')
                integer(receipt['day'],0,supply['days'])
                extra = receipt.get('credit',0)
                integer(receipt['grain'], 0 if extra else 1, limit)
                if receipt['kind'] == 'fire':
                    if receipt['grain'] > remaining:
                        raise ValueError('Battle provision destruction exceeds carried grain')
                    remaining -= receipt['grain']; destroyed += receipt['grain']
                else:
                    whole, credit = divmod(credit + extra, divisor)
                    remaining += receipt['grain'] + whole
                    received += receipt['grain'] + whole
                integer(remaining, 0, limit)
        if (days != supply['days'] or (remaining,credit,consumed,received) !=
                (row['remaining'],row['credit_units'],row['consumed'],row['received'])
                or row['loaded']+received != consumed+remaining+destroyed):
            raise ValueError('Battle provision balance')
    if shortages:
        side = 'attackers' if 'attackers' in shortages else 'defenders'
        if (battle['extended']['withdrawn'] != side
                or battle['outcome'] != ('retreat' if side == 'attackers' else 'victory')):
            raise ValueError('Battle provision withdrawal outcome')
