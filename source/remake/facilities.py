"""City services and disaster preparation shared by players and AI.

Facility access follows the town's actual development.  All previews are pure;
only committed services and a once-per-month disaster settlement sample RNG.
Unverified balance parameters remain explicit, replaceable rules.
"""
from . import grain_rotation
from copy import deepcopy
from dataclasses import replace

from . import disaster_costs, public_granary, seismic_recovery
from .errors import GameError
from . import capital_openings, command_books, economy_rules, grain_market, grain_units, market_pricing
from .officers import parse_officer_ref, deserialize_officer_ref, ref_sort_key, is_generated_ref
from .city_economy import tier_at

from . import scholarship

SCHEMA = scholarship.CURRENT
AI_DEVELOPMENT_FIELD = 'ai_development_version'
AI_DEVELOPMENT_VERSION = 2
LIMIT = 100000000
TOWN_UPGRADE_COSTS = {1: (500, 2_000), 2: (1_000, 4_000)}
# Keep the old development fee field for compatibility with existing catalogues.
# The v1 catalog stores the historical field. Resolve it to the live
# limit on reads, as with the separate scholarship rules below.
PREPAREDNESS_CAP = 100
RULES = dict(town_cap=3, preparedness_cap=99, damage_cap=50,
    initial_preparedness=40, development_per_level_gold=100, medical_gold=50,
    medical_heal_min=35, medical_heal_max=45, study_cap=89,
    study_bands=[[30,30,5,9],[60,20,8,12],[79,10,6,10]],
    prevention_cost_bands=[[50,10,13],[80,13,16],[99,16,19]],
    prevention_effect_min=6, prevention_effect_max=10,
    market_buy_rates={'1':11,'2':10,'3':9}, market_sell_rates={'1':7,'2':8,'3':9},
    trade_batch_grain=100, trade_max_batches=1000,
    flood_months=[5, 6, 7], drought_months=[8, 9], flood_plain_chance=20,
    flood_mountain_chance=20, drought_chance=20, disaster_base_rate=10,
    disasters_enabled=True)
DEFAULT_POLICY = dict(enabled=False, gold_budget=200, gold_floor=100,
    grain_floor=200, grain_target=2000, target_preparedness=70, heal_below=60,
    auto_prevent=True, auto_treat=True, auto_develop=False, auto_study=False,
    auto_trade=False, auto_equip=False)
_FIELDS = {'schema', 'cities', 'factions', 'study', 'last_disaster_month', 'auto_turns'}
HARVEST_MONTH = 9
HARVEST_PERCENT = 20
MARKET_MONTHLY_ADJUSTMENTS = (0, 0, 1, 1, 2, 3, 2, 2, 1, -2, -1, 0)
_CITY_FIELDS = {'owner', 'town', 'preparedness', 'damage'}
_BOOL_POLICY = {'enabled', 'auto_prevent', 'auto_treat', 'auto_develop',
                'auto_study', 'auto_trade', 'auto_equip'}


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _month(state):
    return state.year * 12 + state.month - 1


def _pool(state):
    return state.extension['facilities']


def _rule(game, key):
    value = game.catalog.data.get('facility_rules', {}).get(key, RULES[key])
    if key == 'preparedness_cap':
        return PREPAREDNESS_CAP
    return grain_units.amount(value) if key == 'trade_batch_grain' else value


def _validate_rules(game):
    override=game.catalog.data.get('facility_rules',{})
    if not isinstance(override,dict) or set(override)-set(RULES):
        raise ValueError('Facilities rule fields')
    rules=dict(RULES,**override)
    if rules['preparedness_cap']==99:
        rules['preparedness_cap']=PREPAREDNESS_CAP
    if type(rules['disasters_enabled']) is not bool:
        raise ValueError('Facilities disaster switch')
    for key,low,high in (('initial_preparedness',0,100),('development_per_level_gold',1,LIMIT),
            ('medical_gold',1,LIMIT),('medical_heal_min',1,100),('medical_heal_max',1,100),
            ('prevention_effect_min',1,100),('prevention_effect_max',1,100),
            ('trade_batch_grain',1,LIMIT),('trade_max_batches',1,1000000),
            ('flood_plain_chance',0,100),('flood_mountain_chance',0,100),
            ('drought_chance',0,100),('disaster_base_rate',0,100)):
        if not _int(rules[key],low,high):
            raise ValueError('Facilities numeric rule')
    for key,value in (('town_cap',3),('preparedness_cap',PREPAREDNESS_CAP),('damage_cap',50),('study_cap',89),
            ('trade_batch_grain',100),('trade_max_batches',1000)):
        if type(rules[key]) is not int or rules[key]!=value:
            raise ValueError('Facilities fixed rule boundary')
    if (rules['medical_heal_min']>rules['medical_heal_max']
            or rules['prevention_effect_min']>rules['prevention_effect_max']):
        raise ValueError('Facilities reversed random range')
    for key in ('flood_months','drought_months'):
        values=rules[key]
        if (not isinstance(values,list) or any(not _int(month,1,12) for month in values)
                or len(set(values))!=len(values)):
            raise ValueError('Facilities disaster months')
    if set(rules['flood_months'])&set(rules['drought_months']):
        raise ValueError('Facilities ambiguous disaster month')
    for key,thresholds,width in (('study_bands',[30,60,79],4),('prevention_cost_bands',[50,80,99],3)):
        bands=rules[key]
        if not isinstance(bands,list) or len(bands)!=3:
            raise ValueError('Facilities service bands')
        for row,threshold in zip(bands,thresholds):
            if (not isinstance(row,list) or len(row)!=width
                    or any(not _int(value,1,LIMIT) for value in row) or row[0]!=threshold
                    or (width==4 and not 1<=row[2]<=row[3]<=99)
                    or (width==3 and not 1<=row[1]<=row[2]<=100)):
                raise ValueError('Facilities invalid service band')
    if rules['study_bands']!=RULES['study_bands']:
        raise ValueError('Facilities fixed study bands')
    for key in ('market_buy_rates','market_sell_rates'):
        rates=rules[key]
        if (not isinstance(rates,dict) or set(rates)!={'1','2','3'}
                or any(not _int(value,1,100) for value in rates.values())):
            raise ValueError('Facilities market rates')
    if max(rules['market_sell_rates'].values())>min(rules['market_buy_rates'].values()):
        raise ValueError('Facilities unsupported arbitrage rates')
    regions=game.catalog.data.get('facility_disaster_cities',{})
    if not isinstance(regions,dict) or set(regions)-{'flood','drought'}:
        raise ValueError('Facilities disaster region fields')
    for values in regions.values():
        if (not isinstance(values,list) or any(not isinstance(value,str) or value not in game.catalog.map_cities for value in values)
                or len(set(values))!=len(values)):
            raise ValueError('Facilities disaster region identities')


def _new_city(city, town=1, preparedness=None):
    return dict(owner=city.owner, town=town,
        preparedness=RULES['initial_preparedness'] if preparedness is None else preparedness, damage=0)


def opening_view(data, city):
    capital = capital_openings.opening(data, city)
    if capital:
        return {field: capital[field] for field in ('town', 'preparedness', 'damage')}
    tier = tier_at(data, city, data['start_year'], data['start_month'])
    return dict(town={'normal': 1, 'large': 2, 'giant': 3}[tier],
                preparedness=data.get('facility_rules', {}).get('initial_preparedness', RULES['initial_preparedness']),
                damage=0)


def empty(game, state):
    pool = dict(schema=SCHEMA,
        cities={key: dict(owner=city.owner, **opening_view(game.catalog.data, key))
            for key, city in state.cities.items()},
        factions={owner: grain_units.policy(DEFAULT_POLICY) for owner in sorted(game.catalog.factions) if owner != 'neutral'},
        study={}, last_disaster_month=_month(state),
        auto_turns={owner: 0 for owner in sorted(game.catalog.factions) if owner != 'neutral'})
    if _rule(game, 'disasters_enabled'):
        pool['harvest'] = dict(first_year=state.year, settled_year=0, disasters={})
    # Loaded campaigns retain the AI policy selected at their opening.
    if economy_rules.version(state) == economy_rules.CURRENT and game.catalog.data.get('facility_ai_default', True):
        pool[AI_DEVELOPMENT_FIELD] = AI_DEVELOPMENT_VERSION
    return pool


def synchronize(game, state):
    """Keep actual construction across conquests, without doing work or draws."""
    cities = _pool(state)['cities']
    for key, city in state.cities.items():
        if key not in cities:
            cities[key] = _new_city(city, preparedness=_rule(game, 'initial_preparedness'))
        cities[key]['owner'] = city.owner


def learned_profile(state, ident, base):
    bonus = state.extension.get('facilities', {}).get('study', {}).get(str(ident), 0)
    if not bonus:
        return base
    basis=deepcopy(base.basis)
    basis['intellect']='source_initial_plus_campaign_school_learning'
    return replace(base, intellect=min(100, base.intellect + bonus),
        basis=basis, source_stats=deepcopy(base.source_stats))


def _base_profile(game, state, ident):
    if is_generated_ref(ident):
        from .civil_staff import officer_profile
        return officer_profile(state.extension['civil_staff']['people'][ident])
    return scholarship.base(game.catalog, state, ident)


def _battle_ids(state):
    return {unit['id'] for side in ('attackers', 'defenders')
        for unit in (state.battle or {}).get(side, [])}


def _resident(game, state, city, ident, *, working=False, unused=False, healthy=False, absent=None):
    officer = state.officers.get(ident)
    return bool(officer is not None and ident in city.roster.officer_ids
        and officer.alive and city.owner != 'neutral' and officer.faction_id == city.owner
        and (not healthy or officer.health > 0)
        and (ident not in absent if absent is not None
             else ident not in game._march_ids(state) and ident not in _battle_ids(state))
        and (not working or state.extension.get('civil_staff', {}).get('people', {}).get(ident, {}).get('working', True)))


def _ready(state, owner):
    return bool(owner != 'neutral' and owner not in state.extension.get('ended_factions', [])
        and not state.extension.get('pending_succession', {}).get(owner)
        and state.phase == ('city' if owner == state.player else 'ai'))


def _city(game, state, key, owner, *, action=True, service=None, kind=1):
    if (not _ready(state, owner) or not isinstance(key, str) or key not in state.cities
            or state.cities[key].owner != owner):
        raise GameError('目前不能操作這座城的設施。')
    city = state.cities[key]
    if action:
        command_books.require(state, owner, kind)
    if service in ('school', 'armory') and _pool(state)['cities'][key]['town'] < 2:
        raise GameError('本城尚未開放這項設施，請先開發町。')
    return city


def _payload(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise GameError('設施操作參數無效。')


def _ref(game, value):
    try:
        return parse_officer_ref(value, game.catalog.rules)
    except (TypeError, ValueError) as error:
        raise GameError('請選擇有效的本城武將。') from error


def _actor(game, state, city, value):
    ident = _ref(game, value)
    if not _resident(game, state, city, ident, working=True, unused=True, healthy=True):
        raise GameError('請選擇本城健康、在場且可任職的執行武將。')
    return ident


def _target(game, state, city, value, *, study=False):
    ident = _ref(game, value)
    if not _resident(game, state, city, ident, working=study, unused=study, healthy=study):
        raise GameError('請選擇符合條件且在本城的目標武將。')
    return ident


def _charge(state, city, actor, gold, target=None, *, kind):
    if not _int(gold, 0, LIMIT) or city.gold < gold:
        raise GameError('本城金錢不足，操作未執行。')
    command_books.spend(state, city, kind)
    city.gold -= gold
    for ident in (actor, target):
        if ident is not None:
            state.extension['officer_actions'][str(ident)] = state.turn


def _emit(game, state, kind, city, people, details):
    game._emit_event(state, kind, city_ids=[city.id], factions=[city.owner],
        person_ids=[state.officers[ident].person_id for ident in dict.fromkeys(people)], details=details)


def _recovery_order(game, state, payload, owner, kind):
    _payload(payload, {'city', 'actor'})
    city = _city(game, state, payload['city'], owner, kind=kind)
    actor = _actor(game, state, city, payload['actor'])
    if city.id not in seismic_recovery.sites(state):
        raise GameError('本城沒有震後待辦事項。')
    return city, actor, seismic_recovery.quote(state, city)


def rebuild_city(game, state, payload, owner):
    city, actor, plan = _recovery_order(game, state, payload, owner, 'rebuild_city')
    if not plan['repair']:
        raise GameError('本城震損已修復。')
    _charge(state, city, actor, plan['gold'], kind='rebuild_city')
    seismic_recovery.rebuild(state, city.id, plan['repair'])
    return dict(kind='rebuild_city', repair=plan['repair'], gold=plan['gold'])


def relieve_city(game, state, payload, owner):
    city, actor, plan = _recovery_order(game, state, payload, owner, 'relieve_city')
    if not plan['places']:
        raise GameError('本城無待安置災民，或人口已達上限。')
    if not plan['grain']:
        if 'batch' in plan:
            raise GameError('本城可用糧不足。')
        raise GameError('本城可用糧不足以安置一百人。')
    price = disaster_costs.basis(disaster_costs.district(game, state, city.id), state.officers[actor].profile)
    fee = disaster_costs.relief(plan['grain'], price) if price else plan.get('relief_gold', 0)
    _charge(state, city, actor, fee, kind='relieve_city')
    city.grain -= plan['grain']
    seismic_recovery.house(state, city.id, plan['grain'], assisted=True)
    return dict(kind='relieve_city', grain=plan['grain'], people=plan['grain'], **({'gold': fee} if fee else {}))


def expand_granary(game, state, payload, owner, *, batch=None):
    work = isinstance(payload, dict) and 'work' in payload
    _payload(payload, {'city', 'actor', 'work'} if work else {'city', 'actor'})
    if not public_granary.enabled(state):
        raise GameError('本戰役未啟用分級官倉。')
    city = _city(game, state, payload['city'], owner, kind='expand_granary')
    actor = _actor(game, state, city, payload['actor'])
    if work:
        from . import granary_safety
        return granary_safety.perform(game, state, city, actor, payload['work'], batch=batch)
    offer = public_granary.quote(game, state, city)
    if offer['gold'] is None:
        raise GameError('糧倉已升至最高等級。')
    _charge(state, city, actor, offer['gold'], kind='expand_granary')
    state.extension[public_granary.POOL]['levels'][city.id] = offer['level']+1
    return dict(kind='expand_granary', gold=offer['gold'], level=offer['level']+1)


def develop(game, state, payload, owner):
    _payload(payload, {'city', 'actor'})
    city = _city(game, state, payload['city'], owner, kind='develop_town')
    actor = _actor(game, state, city, payload['actor'])
    row = _pool(state)['cities'][city.id]
    before = row['town']
    if before >= 3:
        raise GameError('本城町等級已達上限。')
    gold, grain = TOWN_UPGRADE_COSTS[before]
    from . import fiscal
    if fiscal.enabled(state):
        keep, food = fiscal.floors(state, city)
        if city.gold-gold < keep or city.grain-grain < food:
            raise GameError('升級前須預留三個月官俸、欠薪與在建工程款。')
    if city.grain < grain:
        raise GameError('本城糧不足，無法提升町等級。')
    _charge(state, city, actor, gold, kind='develop_town')
    city.grain -= grain
    row['town'] += 1
    details = dict(actor=state.officers[actor].person_id, from_town=before,
                   to_town=row['town'], gold=gold, grain=grain)
    _emit(game, state, 'town_developed', city, [actor], details)
    return details


def treat(game, state, payload, owner):
    _payload(payload, {'city', 'actor', 'officer'})
    city = _city(game, state, payload['city'], owner, service='hospital', kind='treat_officer')
    actor = _actor(game, state, city, payload['actor'])
    target = _target(game, state, city, payload['officer'])
    officer = state.officers[target]
    if officer.health >= officer.profile.health_max:
        raise GameError('這名武將的體力已滿，無須治療。')
    gold = _rule(game, 'medical_gold')
    if city.gold < gold:
        raise GameError('本城金錢不足，操作未執行。')
    before = officer.health
    healing = _rule(game, 'medical_heal_min') + state.rng.next() % (
        _rule(game, 'medical_heal_max') - _rule(game, 'medical_heal_min') + 1)
    _charge(state, city, actor, gold, target, kind='treat_officer')
    officer.health = min(officer.profile.health_max, before + healing)
    from . import officer_bonds
    officer_bonds.change(state,actor,target,5,'care')
    details = dict(actor=state.officers[actor].person_id, target=officer.person_id,
        gold=gold, before=before, after=officer.health)
    _emit(game, state, 'officer_treated', city, [actor, target], details)
    return details


def _study_quote(game, state, officer):
    bonus = _pool(state)['study'].get(str(officer.runtime_id), 0)
    return scholarship.quote(officer, bonus)


def study(game, state, payload, owner):
    _payload(payload, {'city', 'actor', 'officer'})
    city = _city(game, state, payload['city'], owner, service='school', kind='study_officer')
    actor = _actor(game, state, city, payload['actor'])
    target = _target(game, state, city, payload['officer'], study=True)
    officer, quote = state.officers[target], _study_quote(game, state, state.officers[target])
    if quote is None:
        raise GameError('這名武將的知已達學問所修學上限。')
    if city.gold < quote['gold']:
        raise GameError('本城金錢不足，操作未執行。')
    _, _, low, high = scholarship.band(quote['before'])
    roll = low + state.rng.next() % (high - low + 1)
    after = min(scholarship.CAP, quote['before'] + scholarship.gain(roll))
    _charge(state, city, actor, quote['gold'], target, kind='study_officer')
    bonus = quote['bonus'] + after - quote['before']
    _pool(state)['study'][str(target)] = bonus
    from . import officer_bonds
    officer_bonds.change(state,actor,target,4,'study')
    officer.profile = learned_profile(state,target,_base_profile(game,state,target))
    details = dict(actor=state.officers[actor].person_id, target=officer.person_id,
        gold=quote['gold'], before=quote['before'], after=after, bonus=bonus, tier=quote['tier'])
    _emit(game, state, 'officer_studied', city, [actor, target], details)
    return details


def market_base(game, town, direction, state):
    rule = 'market_buy_rates' if direction == 'buy' else 'market_sell_rates'
    base = _rule(game, rule)[str(town)]
    if economy_rules.version(state) == economy_rules.CURRENT and direction == 'sell' and town == 3:
        base = min(base, economy_rules.MARKET_TOWN3_SELL_RATE)
    return base


def market_rate(game, town, direction, month, *, state=None, city=None):
    if city is not None:
        quote = market_pricing.snapshot(game, state, city, town)
        if quote is not None:
            return quote[direction]
    return _unpriced_market_rate(game, town, direction, month, state, city)


def _unpriced_market_rate(game, town, direction, month, state, city):
    base = market_base(game, town, direction, state)
    if direction == 'buy' and city is not None and month == state.month:
        from .historical_disasters import premium
        base += premium(state,city)
    return min(100, max(1, base + MARKET_MONTHLY_ADJUSTMENTS[month - 1]))


MARKET_FAILURES = {
    'market_empty': '當地市場可供應的糧食不足。',
    'market_full': '當地市場的剩餘容量不足。',
    'insufficient_gold': '資金不足以購買所需的糧食。',
    'warehouse_full': '糧食的剩餘倉位不足。',
    'insufficient_grain': '官倉可出售的糧食不足。',
    'treasury_full': '金庫的剩餘容量不足。',
}


def _trade_quote(game, state, city, town, direction, *, seats=None):
    price = market_pricing.snapshot(game, state, city.id, town)
    return _trade_at_price(game, state, city, town, direction, price, seats)


def _trade_at_price(game, state, city, town, direction, price, seats):
    rate = price[direction] if price else _unpriced_market_rate(game, town, direction, state.month, state, city.id)
    if direction == 'sell':
        rate = grain_rotation.discount(state, city, rate)
    batch, cap = _rule(game, 'trade_batch_grain'), _rule(game, 'trade_max_batches')
    market = grain_market.available(state, city.id, direction)
    market_batches = None if market is None else market // batch
    if direction == 'buy':
        space = public_granary.room(game, state, city, seats)
        affordable, room = city.gold // rate, space // batch
        limits = dict(affordable_batches=affordable, warehouse_free=space, warehouse_batches=room)
        maximum, constraint = grain_market.purchase_limit(affordable, room, cap, market_batches)
    else:
        from . import strategic_granary
        offered = strategic_granary.available(state,city) if strategic_granary.enabled(state) else city.grain
        limits = dict(grain_batches=offered // batch, treasury_batches=max(0, LIMIT - city.gold) // rate)
        constraints = [(limits['grain_batches'], 'insufficient_grain'),
                       (limits['treasury_batches'], 'treasury_full'), (cap, 'trade_limit')]
        if market_batches is not None:
            constraints.insert(0, (market_batches, 'market_full'))
        maximum, constraint = min(constraints, key=lambda limit: limit[0])
    result = dict(rate=rate, max_batches=maximum, batch_grain=batch)
    if price:
        result['price_token'] = price['token']
    if market is not None:
        result.update(limits, market_batches=market_batches, limiting_reason=constraint,
                      blocked_reason=constraint if maximum == 0 else None)
    return result


def trade(game, state, payload, owner):
    fields = {'city', 'actor', 'direction', 'batches'}
    if isinstance(payload, dict) and 'price_token' in payload:
        fields.add('price_token')
    _payload(payload, fields)
    city = _city(game, state, payload['city'], owner, service='market', kind='trade_grain')
    actor = _actor(game, state, city, payload['actor'])
    direction, batches = payload['direction'], payload['batches']
    if direction not in ('buy', 'sell'):
        raise GameError('請選擇買入或賣出兵糧。')
    quote = _trade_quote(game, state, city, _pool(state)['cities'][city.id]['town'], direction)
    if 'price_token' in payload and (not isinstance(payload['price_token'], str)
                                     or payload['price_token'] != quote.get('price_token')):
        raise GameError(market_pricing.STALE_QUOTE)
    if not _int(batches, 1, quote['max_batches']):
        reason = quote.get('limiting_reason') if type(batches) is int and batches > quote['max_batches'] else None
        raise GameError(MARKET_FAILURES.get(reason, '兵糧交易數量超出可用庫存或上限。'))
    gold, grain = batches * quote['rate'], batches * quote['batch_grain']
    return _settle_grain_trade(game, state, city, actor, direction, batches, grain, gold, quote['rate'])


def emergency_quote(game, state, city, limit):
    town = _pool(state)['cities'][city.id]['town']
    rate = market_rate(game, town, 'buy', state.month, state=state, city=city.id)
    batch = _rule(game, 'trade_batch_grain')
    market = grain_market.available(state, city.id, 'buy')
    grain, constraint = grain_market.purchase_limit(
        city.gold * batch // rate, public_granary.room(game, state, city),
        min(limit, _rule(game, 'trade_max_batches') * batch), market)
    return dict(grain=grain, rate=rate, batches=(grain + batch - 1) // batch,
                gold=(grain * rate + batch - 1) // batch, market_stock=market,
                limiting_reason=constraint, blocked_reason=constraint if not grain else None)


def buy_emergency_grain(game, state, city, actor, owner, limit):
    """Fill up to the ration limit, with partial lots priced at the current rate."""
    city = _city(game, state, city, owner, service='market', kind='trade_grain')
    actor = _actor(game, state, city, actor)
    offer = emergency_quote(game, state, city, limit)
    if not offer['grain']:
        return offer
    return _settle_grain_trade(game, state, city, actor, 'buy', offer['batches'],
                               offer['grain'], offer['gold'], offer['rate'], emergency=True)


def _settle_grain_trade(game, state, city, actor, direction, batches, grain, gold, rate, *, emergency=False,
                        channel=None):
    if direction == 'buy' and grain > public_granary.room(game, state, city):
        raise GameError(MARKET_FAILURES['warehouse_full'])
    _charge(state, city, actor, gold if direction == 'buy' else 0, kind='trade_grain')
    details = dict(actor=state.officers[actor].person_id, direction=direction,
        batches=batches, grain=grain, gold=gold, rate=rate)
    if grain_market.row(state, city.id) is not None:
        grain_market.transfer(state, city.id, direction, grain, gold=gold, rate=rate,
                              channel=channel or ('emergency' if emergency else 'city'), payer=city.id)
        details['market_city'] = city.id
    if direction == 'buy':
        city.grain += grain
    else:
        city.gold += gold
        city.grain -= grain
    if emergency:
        details['emergency'] = True
    _emit(game, state, 'grain_traded', city, [actor], details)
    return details


def _equipment():
    from . import equipment
    return equipment


def buy(game, state, payload, owner):
    _payload(payload, {'city', 'actor', 'officer', 'slot', 'item'})
    city = _city(game, state, payload['city'], owner, service='armory', kind='buy_equipment')
    actor = _actor(game, state, city, payload['actor'])
    target = _target(game, state, city, payload['officer'])
    slot, ident = payload['slot'], payload['item']
    if slot not in ('weapon', 'armor') or not _int(ident, 0, len(_equipment().WEAPONS)-1 if slot == 'weapon' else len(_equipment().ARMORS)-1):
        raise GameError('請選擇有效的武器或防具。')
    merchandise = _equipment().purchase_quote(game,state,city,target,slot,ident)
    officer, field = state.officers[target], slot + '_id'
    previous = getattr(officer, field)
    if previous == ident:
        raise GameError('這名武將已持有這件裝備。')
    _charge(state, city, actor, merchandise['price'], target, kind='buy_equipment')
    _equipment().claim_purchase(game,state,city,target,slot,ident)
    details = dict(actor=state.officers[actor].person_id, target=officer.person_id,
        slot=slot, item=ident, previous=previous, gold=merchandise['price'])
    _emit(game, state, 'equipment_bought', city, [actor, target], details)
    return details


def _prevention_work(game, intellect):
    # The signed v1 cost table ends at 99. Its final band also prices
    # intellect 100, with the actual ability used for the effect below.
    bands = _rule(game, 'prevention_cost_bands')
    _, low, high = next((band for band in bands if intellect <= band[0]), bands[-1])
    return low, high


def _prevention_quote(game, city, row, officer, price=None):
    intellect = officer.profile.intellect
    low, high = _prevention_work(game, intellect)
    gain_min = ((low * intellect // 100) * _rule(game,'prevention_effect_min')) // 10
    gain_max = ((high * intellect // 100) * _rule(game,'prevention_effect_max')) // 10
    repair_min = min(row['damage'], max(1, gain_min // 2))
    repair_max = min(row['damage'], max(1, gain_max // 2))
    if price:
        low, high = (disaster_costs.fee(base, price['factor']) for base in
                     (disaster_costs.PREVENTION[0], disaster_costs.PREVENTION[-1]))
    return dict(gold_min=low, gold_max=high, gain_min=min(100-row['preparedness'], gain_min),
        **({'cost_basis': price} if price else {}),
        gain_max=min(100-row['preparedness'], gain_max),
        preparedness_min=min(100, row['preparedness']+gain_min),
        preparedness_max=min(100, row['preparedness']+gain_max),
        damage_min=max(0, row['damage']-repair_max), damage_max=max(0, row['damage']-repair_min),
        can_prevent=city.gold >= high and (row['preparedness'] < 100 or row['damage'] > 0))


def prevent(game, state, payload, owner):
    _payload(payload, {'city', 'actor'})
    city = _city(game, state, payload['city'], owner, kind='improve_prevention')
    actor = _actor(game, state, city, payload['actor'])
    row = _pool(state)['cities'][city.id]
    officer = state.officers[actor]
    price = disaster_costs.basis(disaster_costs.district(game, state, city.id), officer.profile)
    quote = _prevention_quote(game, city, row, officer, price)
    if row['preparedness'] == 100 and not row['damage']:
        raise GameError('本城防災已滿且沒有災損，無須整備。')
    if city.gold < quote['gold_max']:
        raise GameError('本城金錢不足以支付防災最高報價，操作未執行。')
    low, high = _prevention_work(game, officer.profile.intellect)
    roll = state.rng.next()
    work = low + roll % (high-low+1)
    bases = disaster_costs.PREVENTION
    gold = disaster_costs.fee(bases[roll % len(bases)], price['factor']) if price else work
    effect = _rule(game,'prevention_effect_min') + state.rng.next() % (
        _rule(game,'prevention_effect_max')-_rule(game,'prevention_effect_min')+1)
    raw_gain = ((work * officer.profile.intellect // 100) * effect) // 10
    before_p, before_d = row['preparedness'], row['damage']
    gain, repair = min(100-before_p, raw_gain), min(before_d, max(1, raw_gain//2))
    _charge(state, city, actor, gold, kind='improve_prevention')
    row.update(preparedness=before_p+gain, damage=before_d-repair)
    seismic_recovery.repaired(state, city.id, repair)
    details = dict(actor=state.officers[actor].person_id, gold=gold, gain=gain, repair=repair,
        preparedness_before=before_p, preparedness_after=row['preparedness'],
        damage_before=before_d, damage_after=row['damage'])
    if price:
        details['cost_factor'] = price['factor']
    _emit(game, state, 'prevention_improved', city, [actor], details)
    return details


def _validate_policy(policy):
    if not isinstance(policy, dict) or set(policy) != set(DEFAULT_POLICY):
        raise ValueError('Facility policy fields')
    if any(type(policy[key]) is not bool for key in _BOOL_POLICY):
        raise ValueError('Facility policy switches')
    for key, low, high in (('gold_budget', 0, 1000000), ('gold_floor', 0, LIMIT),
            ('grain_floor', 0, LIMIT), ('grain_target', 0, LIMIT), ('target_preparedness', 0, 100),
            ('heal_below', 1, 100)):
        if not _int(policy[key], low, high):
            raise ValueError('Facility policy limits')
    if policy['grain_target'] < policy['grain_floor']:
        raise ValueError('Facility target below reserve floor')


def set_policy(game, state, payload, owner):
    _payload(payload, {'faction', 'policy'})
    if (not _ready(state, owner) or payload['faction'] != owner
            or owner not in _pool(state)['factions'] or not isinstance(payload['policy'], dict)
            or set(payload['policy'])-set(DEFAULT_POLICY)):
        raise GameError('設施方針參數無效。')
    revised = dict(_pool(state)['factions'][owner], **payload['policy'])
    try:
        _validate_policy(revised)
    except (ValueError, TypeError) as error:
        raise GameError('設施方針超出允許範圍或目標低於保留量。') from error
    _pool(state)['factions'][owner] = revised


def adjusted_income(state, city_id, income):
    damage = state.extension.get('facilities', {}).get('cities', {}).get(city_id, {}).get('damage', 0)
    return income_after_damage(income, damage)


def income_after_damage(income, damage):
    return {key: value * (100-damage) // 100 for key, value in income.items()}


def _disaster_band(preparedness):
    # Residual proportion of a separate base disaster, not the whole warehouse.
    if preparedness == 100:
        return 0, 10, 15
    if preparedness >= 80:
        return 20, 7, 12
    if preparedness >= 50:
        return 40, 5, 10
    if preparedness >= 20:
        return 60, 1, 5
    return (80, 0, 0) if preparedness else (100, 0, 0)


def _recover_harvest_history(game, state):
    pool = _pool(state)
    first_disaster = min([*_rule(game, 'flood_months'), *_rule(game, 'drought_months')],
                         default=HARVEST_MONTH + 1)
    event_log = state.extension.get('events', {})
    rows = event_log.get('items', [])
    complete = (event_log.get('next_id') == 1
                or rows and (rows[0]['id'] == 1
                             or (rows[0]['year'], rows[0]['month']) < (state.year, first_disaster)))
    before_season = pool['last_disaster_month'] < state.year * 12 + first_disaster - 1
    # Do not infer an unaffected city from a truncated event log.
    first_year = state.year if before_season or complete else state.year + 1
    disasters = {key: row['year'] for row in rows
                 if row['kind'] == 'city_disaster' and row['year'] == state.year
                 for key in row['city_ids']}
    return dict(first_year=first_year, settled_year=0, disasters=disasters)


def harvest_bonus(game, state, city):
    """Return this city's September bonus, or None if the city is ineligible."""
    if state.month != HARVEST_MONTH or city.owner == 'neutral' or not _rule(game, 'disasters_enabled'):
        return None
    history = _pool(state).get('harvest') or _recover_harvest_history(game, state)
    if (state.year < history['first_year'] or history['settled_year'] >= state.year
            or history['disasters'].get(city.id) == state.year):
        return None
    from .city_economy import monthly_income
    from .domestic import earned_grain

    income = monthly_income(game, city.id, state)
    production = income['grain'] + earned_grain(state, city.id, income)
    return production * HARVEST_PERCENT // 100


def close_harvest(game, state):
    """Snapshot eligibility and September production before advancing the calendar."""
    if state.month != HARVEST_MONTH or not _rule(game, 'disasters_enabled'):
        return {}
    pool = _pool(state)
    if 'harvest' not in pool:
        pool['harvest'] = _recover_harvest_history(game, state)
    history = pool['harvest']
    awards = {}
    for city in sorted(state.cities.values(), key=lambda city: city.id):
        bonus = harvest_bonus(game, state, city)
        if bonus is not None:
            awards[city.id] = bonus
    if history['first_year'] <= state.year:
        history['settled_year'] = state.year
    return awards


def settle_harvest(game, state, awards):
    """Credit the bonus before the last ration debit and report the player's cities."""
    from . import winter_climate, winter_weather
    trace = winter_climate.enabled(state) and winter_weather.observing()
    player_awards = {}
    seats = public_granary.headquarters(game, state)
    for key, bonus in awards.items():
        city = state.cities[key]
        stored = public_granary.credit_crop(game, state, city, bonus, seats)
        if trace:
            winter_weather.report('agriculture_harvest', year=state.year, month=HARVEST_MONTH,
                                  city=key, owner=city.owner, award=bonus, stored=stored)
        if city.owner == state.player:
            player_awards[key] = stored
    if player_awards:
        game._emit_event(state, 'city_harvest', city_ids=list(player_awards),
                         factions=[state.player], details=dict(bonuses=list(player_awards.values())))


def month_rollover(game, state):
    pool, month = _pool(state), _month(state)
    if pool['last_disaster_month'] >= month:
        return []
    pool['last_disaster_month'] = month
    if not _rule(game, 'disasters_enabled'):
        return []
    if 'harvest' not in pool:
        pool['harvest'] = _recover_harvest_history(game, state)
    from . import linked_weather
    if linked_weather.enabled(state):
        return []  # The shared ten-day clock now owns flood and drought.
    kind = ('flood' if state.month in _rule(game, 'flood_months') else
            'drought' if state.month in _rule(game, 'drought_months') else None)
    if kind is None:
        return []
    from . import public_works, regional_hazards
    protection = public_works.protections(state, state.turn)
    configured = game.catalog.data.get('facility_disaster_cities', {})
    allowed = set(configured[kind]) if kind in configured else set(state.cities)
    results = []
    for key, city in sorted(state.cities.items()):
        if city.owner == 'neutral' or key not in allowed:
            continue
        terrain = game.catalog.map_cities[key].get('terrain', 'plain')
        chance = (_rule(game, 'flood_mountain_chance') if terrain == 'mountain'
            else _rule(game, 'flood_plain_chance')) if kind == 'flood' else _rule(game, 'drought_chance')
        if state.rng.next() % 100 >= chance:
            continue
        if key in protection and regional_hazards.roll(state.seed, state.turn, 'irrigation', key, kind) < protection[key][kind]:
            continue
        results.append(apply_water_loss(game, state, city, kind))
    return results


def apply_water_loss(game, state, city, kind, *, severity=3, weather_roll=None):
    """One material settlement per affected owner, shared with legacy months."""
    key = city.id
    pool = _pool(state)
    pool['harvest']['disasters'][key] = state.year
    row = pool['cities'][key]
    before_p, before_d = row['preparedness'], row['damage']
    residual, low, high = _disaster_band(before_p)
    rate = _rule(game, 'disaster_base_rate') * residual * severity // 300
    from .irrigation import residual as water_loss
    gold = city.gold * rate // 100 if kind == 'flood' else 0
    from . import granary_safety
    if granary_safety.enabled(state):
        grain = granary_safety.charge(state, city, kind, granary_safety.RATES[kind][severity-1])
    else:
        grain = water_loss(state, key, kind, state.turn, city.grain * rate // 100)
        city.grain -= grain
    damage = water_loss(state, key, kind, state.turn, rate)
    reserves = city.reserves * rate // 100 if kind == 'drought' else 0
    drop = 0
    if high:
        draw = state.rng.next() if weather_roll is None else weather_roll
        drop = low + draw % (high-low+1)
    city.gold -= gold
    city.reserves -= reserves
    state.soldiers['lost'] += reserves
    row.update(preparedness=max(0, before_p-drop), damage=min(50, before_d+damage))
    from .city_development import on_disaster
    on_disaster(game, state, key, kind, rate)
    details = dict(disaster=kind, gold=gold, grain=grain, reserves=reserves, rate=rate,
        preparedness_before=before_p, preparedness_after=row['preparedness'],
        damage_before=before_d, damage_after=row['damage'])
    _emit(game, state, 'city_disaster', city, [], details)
    return dict(city=key, **details)


def _ai_uses_population_cap(game, state, owner):
    from .city_development import _rules

    return (owner != state.player and _pool(state).get(AI_DEVELOPMENT_FIELD) in (1, AI_DEVELOPMENT_VERSION)
            and economy_rules.version(state) == economy_rules.CURRENT
            and _rules(game)['enabled'])


def develop_at_population_cap(game, state, owner, city_ids, *, hold_grain=(), budgets=None):
    """Use city surplus for AI construction before ordinary domestic work."""
    pool = _pool(state)
    policy = pool['factions'].get(owner)
    if (not policy or not policy['enabled'] or not policy['auto_develop'] or not _ready(state, owner)
            or not _ai_uses_population_cap(game, state, owner)):
        return []
    from functools import cache
    from fractions import Fraction
    from . import city_economy, domestic, fiscal, military_budget

    ranked = pool[AI_DEVELOPMENT_FIELD] >= 2
    development = state.extension.get('city_development', {}).get('cities', {})
    candidates = {}
    absent = None

    def funded(key):
        city = state.cities[key]
        town = pool['cities'][key]['town']
        cost = TOWN_UPGRADE_COSTS.get(town)
        if cost is None or development.get(key, {}).get('population', 0) < economy_rules.TOWN_AGRICULTURE[town].population_cap:
            return False
        gold, grain = fiscal.floors(state, city, policy['gold_floor'], policy['grain_floor'])
        return city.gold - cost[0] >= gold and city.grain - cost[1] >= grain

    def protected_after_payment(key):
        reserve = budgets.get(key, {})
        if reserve.get('deficit') or reserve.get('reserved_grain'):
            return False
        town = pool['cities'][key]['town']
        return (not ranked or state.cities[key].grain - TOWN_UPGRADE_COSTS[town][1]
                >= reserve.get('target', 0) - reserve.get('timely', 0))

    @cache
    def monthly_net(key, level):
        income = city_economy.monthly_income(game, key, state, town=level)
        return (income['grain'] + domestic.earned_grain(state, key, income)
                - city_economy.civilian_grain(development[key]['population'], level, state=state))

    @cache
    def priority(key, level):
        # The two prices have the same gold/grain ratio and each costs one order.
        # Garrison and payroll are identical on both sides of this projection.
        gain = monthly_net(key, level + 1) - monthly_net(key, level)
        gold, grain = TOWN_UPGRADE_COSTS[level]
        return (-Fraction(max(gain, 0), grain), -gain, gold, key)

    for key in city_ids:
        if not command_books.can_spend(state, owner, 'develop_town'):
            break
        if key in hold_grain or key not in pool['cities'] or state.cities[key].owner != owner or not funded(key):
            continue
        if budgets is None:
            budgets = military_budget.budgets(game, state, owner)
        if not protected_after_payment(key):
            continue
        if absent is None:
            absent = game._march_ids(state) | _battle_ids(state)
        city = state.cities[key]
        actor = min((ident for ident in city.roster.officer_ids
                     if _resident(game, state, city, ident, working=True, healthy=True, absent=absent)),
                    key=lambda ident: (-state.officers[ident].profile.intellect,
                                       -state.officers[ident].profile.virtue, ref_sort_key(ident)), default=None)
        if actor is not None:
            candidates[key] = actor

    results = []
    while candidates and command_books.can_spend(state, owner, 'develop_town'):
        key = (min(candidates, key=lambda k: priority(k, pool['cities'][k]['town']))
               if ranked and len(candidates) > 1 else next(iter(candidates)))
        receipt = develop(game, state, dict(city=key, actor=candidates[key]), owner)
        results.append(dict(city=key, **receipt))
        # This order only changes the paying city's level, stocks and the shared books.
        if not funded(key) or not protected_after_payment(key):
            del candidates[key]
    return results


def auto_turn(game, state, owner, *, hold_grain=(), food_priority=(), allow_stockpiling=True):
    pool = _pool(state)
    if owner not in pool['factions'] or not _ready(state, owner) or pool['auto_turns'][owner] == state.turn:
        return []
    pool['auto_turns'][owner] = state.turn
    policy = pool['factions'][owner]
    if not policy['enabled']:
        return []
    from . import fiscal
    reserves = {}
    routine_development = policy['auto_develop'] and not _ai_uses_population_cap(game, state, owner)
    # Facility services can change funds, health and equipment, but never move people.
    absent = game._march_ids(state) | _battle_ids(state)
    seats = public_granary.owner_seat(game, state, owner)
    holdings = sorted((k, c) for k, c in state.cities.items() if c.owner == owner)
    budget, results = policy['gold_budget'], []
    for _ in range(command_books.MAXIMUM):
        completed = len(results)
        for key, city in holdings:
            if key in food_priority or not command_books.can_spend(state, owner):
                continue
            actors = [i for i in city.roster.officer_ids
                if _resident(game, state, city, i, working=True, unused=True, healthy=True, absent=absent)]
            if not actors:
                continue
            actor = min(actors, key=lambda i: (-state.officers[i].profile.intellect,
                -state.officers[i].profile.virtue, ref_sort_key(i)))
            # This pass changes stocks but never rosters or work commitments.
            if key not in reserves:
                reserves[key] = fiscal.floors(state, city, policy['gold_floor'], policy['grain_floor'])
            gold_floor, grain_floor = reserves[key]
            row, available = pool['cities'][key], min(budget, max(0, city.gold-gold_floor))
            choice = None
            can_trade = (policy['auto_trade'] and command_books.can_spend(state, owner, 'trade_grain')
                         and grain_rotation.policy(state, key) != 'manual')
            if can_trade and allow_stockpiling and city.grain < policy['grain_target']:
                quote = _trade_quote(game, state, city, row['town'], 'buy', seats=seats)
                batch = quote['batch_grain']
                batches = min(quote['max_batches'], available // quote['rate'],
                              (policy['grain_target'] - city.grain + batch - 1) // batch)
                if batches:
                    choice = (trade, dict(city=key, actor=actor, direction='buy', batches=batches))
            if (choice is None and policy['auto_prevent'] and (row['damage'] or row['preparedness'] < policy['target_preparedness'])
                    and command_books.can_spend(state, owner, 'improve_prevention')):
                officer = state.officers[actor]
                price = disaster_costs.basis(disaster_costs.district(game, state, key), officer.profile)
                prevention = _prevention_quote(game, city, row, officer, price)
                if prevention['gold_max'] <= available and (prevention['gain_max'] > 0 or row['damage']):
                    choice = (prevent, dict(city=key, actor=actor))
            patients = [i for i in city.roster.officer_ids if _resident(game, state, city, i, absent=absent)
                and state.officers[i].health < min(policy['heal_below'], state.officers[i].profile.health_max)]
            if choice is None and command_books.can_spend(state, owner, 'treat_officer') and policy['auto_treat'] and patients and _rule(game, 'medical_gold') <= available:
                patient = min(patients, key=lambda i: (state.officers[i].health, ref_sort_key(i)))
                choice = (treat, dict(city=key, actor=actor, officer=patient))
            if (choice is None and can_trade and key not in hold_grain
                    and city.gold < gold_floor and city.grain > max(grain_floor,policy['grain_target'])):
                quote = _trade_quote(game, state, city, row['town'], 'sell')
                batches = min(quote['max_batches'], (city.grain-max(grain_floor,policy['grain_target']))//quote['batch_grain'],
                    (gold_floor-city.gold+quote['rate']-1)//quote['rate'])
                if batches:
                    choice = (trade, dict(city=key, actor=actor, direction='sell', batches=batches))
            if choice is None and policy['auto_equip'] and row['town'] >= 2:
                people = sorted((i for i in city.roster.officer_ids if _resident(game,state,city,i,absent=absent)),
                    key=lambda i: (-state.officers[i].profile.martial_strength, ref_sort_key(i)))
                for target in people:
                    for slot in ('weapon','armor'):
                        officer = state.officers[target]
                        field = 'attack' if slot == 'weapon' else 'defense'
                        old_effect = _equipment().duel_adjustment(officer.weapon_id,officer.armor_id,
                            officer.profile.martial_strength)[field]
                        def effect(item):
                            return _equipment().duel_adjustment(
                                item['id'] if slot == 'weapon' else officer.weapon_id,
                                item['id'] if slot == 'armor' else officer.armor_id,
                                officer.profile.martial_strength)[field]
                        owned=[item for item in _equipment().owned_for(game,state,target)
                            if item['slot']==slot and effect(item)>old_effect]
                        if owned and command_books.can_spend(state, owner, 'equip_owned'):
                            item=min(owned,key=lambda item:(-effect(item),item['id']))
                            choice=(_equipment().equip_owned,dict(city=key,actor=actor,officer=target,slot=slot,item=item['id']))
                            break
                        if not command_books.can_spend(state, owner, 'buy_equipment'):
                            continue
                        offers = [item for item in _equipment().affordable_offers(game, state, city, officer, slot, available)
                                  if effect(item) > old_effect]
                        if offers:
                            item = min(offers,key=lambda item: (-effect(item),item['price'],item['id']))
                            choice = (buy, dict(city=key, actor=actor, officer=target, slot=slot, item=item['id']))
                            break
                    if choice:
                        break
            if (choice is None and routine_development and key not in hold_grain and row['town'] < 3
                    and command_books.can_spend(state, owner, 'develop_town')):
                gold, grain = TOWN_UPGRADE_COSTS[row['town']]
                if gold <= available and grain + grain_floor <= city.grain:
                    choice = (develop, dict(city=key,actor=actor))
            if (choice is None and policy['auto_develop'] and public_granary.enabled(state)
                    and command_books.can_spend(state, owner, 'expand_granary')):
                storage = public_granary.quote(game, state, city, seats)
                if (storage['gold'] is not None and storage['gold'] <= available
                        and city.grain*10 >= storage['capacity']*9):
                    choice = (expand_granary, dict(city=key, actor=actor))
            if choice is None and command_books.can_spend(state, owner, 'study_officer') and policy['auto_study'] and row['town'] >= 2:
                students = [i for i in actors if (quote := _study_quote(game,state,state.officers[i])) is not None
                    and quote['gold'] <= available]
                if students:
                    target = min(students,key=lambda i:(state.officers[i].profile.intellect,ref_sort_key(i)))
                    choice = (study,dict(city=key,actor=actor,officer=target))
            if choice is not None:
                before = city.gold
                receipt = choice[0](game,state,choice[1],owner)
                budget -= max(0,before-city.gold)
                results.append(dict(city=key,**receipt))
        if len(results) == completed:
            break
    return results


def view(game, state, *, cost_cache=None):
    rules = deepcopy(RULES)
    if state is not None:
        rules.update(deepcopy(game.catalog.data.get('facility_rules',{})))
    rules.update(preparedness_cap=PREPAREDNESS_CAP, study_cap=scholarship.CAP, study_step=scholarship.STEP,
                 study_bands=[[limit, fee, scholarship.gain(low), scholarship.gain(high)]
                              for limit, fee, low, high in scholarship.BANDS])
    result = dict(schema=SCHEMA, rules=rules, cities={}, factions={},
        equipment_catalog={slot:deepcopy(list(rows)) for slot,rows in
            (('weapon',_equipment().WEAPONS),('armor',_equipment().ARMORS))})
    if state is None:
        return result
    pool = _pool(state)
    absent = game._march_ids(state) | _battle_ids(state)
    seats = public_granary.headquarters(game, state)
    if public_granary.enabled(state):
        result['headquarters'] = seats
    from . import granary_safety
    resilient = granary_safety.enabled(state)
    if resilient:
        from . import industry, workforce, regional_hazards
        batch = workforce.index(state, industry.pool(state))
        risks, _ = granary_safety.fire_risks(game, state, regional_hazards.current(state))
    result['factions'] = {owner: dict(policy=deepcopy(policy)) for owner,policy in pool['factions'].items()}
    for key, city in state.cities.items():
        row = pool['cities'][key]
        residents = sorted((i for i in city.roster.officer_ids if _resident(game,state,city,i,absent=absent)),key=ref_sort_key)
        actors = [i for i in residents if _resident(game,state,city,i,working=True,unused=True,healthy=True,absent=absent)]
        ready = _ready(state,city.owner) and command_books.can_spend(state,city.owner) and bool(actors)
        patients = [dict(id=i,before=state.officers[i].health,
            heal_min=_rule(game,'medical_heal_min'),heal_max=_rule(game,'medical_heal_max'),
            after_min=min(state.officers[i].profile.health_max,state.officers[i].health+_rule(game,'medical_heal_min')),
            after_max=min(state.officers[i].profile.health_max,state.officers[i].health+_rule(game,'medical_heal_max')),
            gold=_rule(game,'medical_gold'),can_treat=ready and command_books.can_spend(state,city.owner,'treat_officer') and city.gold>=_rule(game,'medical_gold'))
            for i in residents if state.officers[i].health<state.officers[i].profile.health_max]
        students = []
        if row['town']>=2:
            for i in actors:
                quote=_study_quote(game,state,state.officers[i])
                if quote is not None:
                    students.append(dict(quote,can_study=ready and command_books.can_spend(state,city.owner,'study_officer') and city.gold>=quote['gold']))
        stock = {slot:[] for slot in ('weapon','armor')}
        if row['town']>=2 and city.owner==state.player:
            for slot in stock:
                for item in _equipment().shop_stock(game,state,city,slot):
                    targets=item['eligible_targets']
                    stock[slot].append(dict(item,eligible_targets=targets,
                        can_buy=ready and command_books.can_spend(state,city.owner,'buy_equipment') and bool(targets) and city.gold>=item['price']))
        development_gold, development_grain = TOWN_UPGRADE_COSTS.get(row['town'], (0, 0))
        # The buy, sell and market panels describe the same city snapshot.
        # Commands always read a fresh quote, including later this turn.
        price = market_pricing.snapshot(game, state, key, row['town'])
        prevention = {}
        can_pay = ready and command_books.can_spend(state, city.owner, 'improve_prevention')
        scope = disaster_costs.district(game, state, key, cost_cache) if actors else None
        for ident in actors:
            officer = state.officers[ident]
            quote = _prevention_quote(game, city, row, officer, disaster_costs.basis(scope, officer.profile))
            quote['can_prevent'] = can_pay and quote['can_prevent']
            prevention[str(ident)] = quote
        from . import fiscal
        keep, food = fiscal.floors(state, city) if ready else (0, 0)
        result['cities'][key]=dict(owner=city.owner,town=row['town'],preparedness=row['preparedness'],damage=row['damage'],
            services=['hospital','market']+(['school','armory'] if row['town']>=2 else []),
            can_manage=_ready(state,city.owner),can_act=ready,eligible_actors=actors,
            patients=patients,students=students,equipment_targets=residents,stock=stock,
            develop=dict(from_town=row['town'],to_town=min(3,row['town']+1),gold=development_gold,grain=development_grain,
                can_develop=ready and row['town']<3 and command_books.can_spend(state,city.owner,'develop_town')
                    and city.gold>=development_gold+keep and city.grain>=development_grain+food),
            trade={direction:_trade_at_price(game, state, city, row['town'], direction, price, seats)
                   for direction in ('buy', 'sell')},
            prevention_quotes=prevention)
        if public_granary.enabled(state):
            offer = public_granary.quote(game, state, city, seats)
            offer['can_expand'] = (ready and offer['gold'] is not None and city.gold >= offer['gold']
                                   and command_books.can_spend(state, city.owner, 'expand_granary'))
            if resilient:
                info = granary_safety.service(state, key, batch)
                info['can_service'] = bool(ready and info.get('available')
                                           and command_books.can_spend(state, city.owner, 'expand_granary'))
                info['fire_risk'] = risks[key]
                offer['safety'] = info
            result['cities'][key]['granary'] = offer
        market = grain_market.row(state, key)
        if market is not None:
            result['cities'][key]['market'] = dict(market, next_restock_month=(state.month % 12) + 1,
                next_restock_year=state.year + (state.month == 12))
            if (city.owner == state.player or state.player == 'observer') and market_pricing.stage(state):
                result['cities'][key]['market']['price'] = price
    seismic_recovery.overview(state, result['cities'])
    if economy_rules.version(state) == economy_rules.CURRENT:
        rates = result['rules']['market_sell_rates']
        rates['3'] = min(rates['3'], economy_rules.MARKET_TOWN3_SELL_RATE)
    return result


def validate(game, state):
    _validate_rules(game)
    pool = _pool(state)
    if not isinstance(pool,dict) or set(pool)-{'harvest', AI_DEVELOPMENT_FIELD, disaster_costs.FIELD}!=_FIELDS or pool['schema'] not in (SCHEMA, scholarship.LEGACY):
        raise ValueError('Facilities schema')
    if disaster_costs.FIELD in pool and not disaster_costs.valid(state, pool[disaster_costs.FIELD]):
        raise ValueError('Disaster cost version')
    if AI_DEVELOPMENT_FIELD in pool:
        ai_version = pool[AI_DEVELOPMENT_FIELD]
        if (type(ai_version) is not int or ai_version not in (1, AI_DEVELOPMENT_VERSION)
                or economy_rules.version(state) != economy_rules.CURRENT):
            raise ValueError('Facilities AI development version')
    if not isinstance(pool['cities'],dict) or set(pool['cities'])!=set(state.cities):
        raise ValueError('Facilities city domain')
    owners=set(game.catalog.factions)-{'neutral'}
    if not isinstance(pool['factions'],dict) or set(pool['factions'])!=owners:
        raise ValueError('Facilities policy domain')
    for policy in pool['factions'].values():
        _validate_policy(policy)
    if not isinstance(pool['auto_turns'],dict) or set(pool['auto_turns'])!=owners:
        raise ValueError('Facilities automatic receipt domain')
    if any(not _int(turn,0,state.turn) for turn in pool['auto_turns'].values()):
        raise ValueError('Facilities automatic receipt')
    if not _int(pool['last_disaster_month'],game.catalog.data.get('start_year',state.year)*12+
            game.catalog.data.get('start_month',state.month)-1,_month(state)):
        raise ValueError('Facilities monthly receipt')
    if 'harvest' in pool:
        history = pool['harvest']
        if (not isinstance(history, dict) or set(history) != {'first_year', 'settled_year', 'disasters'}
                or not _int(history['first_year'], game.catalog.data.get('start_year', 1), state.year + 1)
                or not _int(history['settled_year'], 0, state.year - (state.month <= HARVEST_MONTH))
                or 0 < history['settled_year'] < history['first_year']
                or not isinstance(history['disasters'], dict)
                or set(history['disasters']) - set(game.catalog.map_cities)
                or any(not _int(year, max(1, history['first_year'] - 1), state.year)
                       for year in history['disasters'].values())):
            raise ValueError('Facilities harvest history')
    for key,city in state.cities.items():
        row=pool['cities'][key]
        if (not isinstance(row,dict) or set(row)!=_CITY_FIELDS or row['owner']!=city.owner
                or not _int(row['town'],1,3) or not _int(row['preparedness'],0,100) or not _int(row['damage'],0,50)):
            raise ValueError('Facilities city fields')
    if not isinstance(pool['study'],dict) or len(pool['study'])>len(state.officers):
        raise ValueError('Facilities study domain')
    for key,bonus in pool['study'].items():
        ident=deserialize_officer_ref(key,game.catalog.rules)
        if ident not in state.officers or not _int(bonus,1,89):
            raise ValueError('Facilities study reference')
        base=_base_profile(game,state,ident)
        # Validate against the earliest attainable base, not today's career stage.
        # v1 may already contain scores above 85; these cannot enroll again.
        track = () if is_generated_ref(ident) else scholarship.path(game.catalog, state, ident)
        start = game.catalog.data['start_year']
        floor = scholarship.rating(track, start) if track else base.intellect
        cap = RULES['study_cap'] if pool['schema'] == scholarship.LEGACY else scholarship.CAP
        if bonus > cap-floor or state.officers[ident].profile != learned_profile(state, ident, base):
            raise ValueError('Facilities learned profile')
