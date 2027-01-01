"""Disaster 1.11. Read-only emergency priorities, paid through ordinary orders.

A player view reuses its city quotes. The AI builds one snapshot immediately
before opening its city queue and commits at most one order per affected city.
Nothing here advances the disaster clock or persists a second order ledger.
"""
from . import (city_development, city_economy, command_books, disaster_costs, facilities, epidemics,
               historical_disasters, public_granary, regional_hazards,
               seismic_belts, seismic_damage, seismic_recovery, strategic_granary)
from .officers import ref_sort_key
from .errors import GameError


def enabled(state):
    return state.extension.get('road_disasters', {}).get('version') in seismic_belts.RESPONSE_VERSIONS


def _affected(state):
    """A historic entry alone (deaths, moved households, old ruptures) is not a new emergency."""
    keys = set(regional_hazards.pool(state)['crop'])
    episode = historical_disasters.active(state)
    if episode:
        keys.update(episode.sites)
    keys.update(key for key, row in seismic_recovery.sites(state).items()
                if row['damage'] or row['waiting'])
    keys.update(key for key, row in seismic_damage.sites(state).items()
                if row['wall'] or row['timers'])
    keys.update(key for key, row in state.extension['facilities']['cities'].items() if row['damage'])
    keys.update(k for k in epidemics.sites(state) if epidemics.active(state, k))
    return keys


def _personnel(game, state, city, absent, facility):
    if facility is not None:
        actors = facility['eligible_actors']
        patients = [row['id'] for row in facility['patients']]
    else:
        residents = [i for i in city.roster.officer_ids
                     if facilities._resident(game, state, city, i, absent=absent)]
        actors = [i for i in residents if facilities._resident(
            game, state, city, i, working=True, healthy=True, unused=True, absent=absent)]
        patients = [i for i in residents if state.officers[i].health < state.officers[i].profile.health_max]
    officers = state.officers
    scaled = disaster_costs.enabled(state)

    def priority(ident):
        profile = officers[ident].profile
        skill = city_development.development_skill(profile, 'land') if scaled else profile.intellect
        return -skill, -profile.intellect, -profile.virtue, ref_sort_key(ident)

    actor = min(actors, key=priority, default=None)
    patient = min(patients, key=lambda i: (officers[i].health, ref_sort_key(i)), default=None)
    return actor, patient


def _city_orders(game, state, city, monthly, absent, seats, catalog):
    key = city.id
    row = state.extension['facilities']['cities'][key]
    district = state.extension['city_development']['cities'][key]
    facility = catalog['facilities']['cities'][key] if catalog else None
    actor, patient = _personnel(game, state, city, absent, facility)
    if actor is None:
        return
    recovery = {}
    if key in seismic_recovery.sites(state):
        recovery = facility['recovery'] if facility else seismic_recovery.quote(state, city)
    cost_cache = {}
    price = (facility['prevention_quotes'][str(actor)].get('cost_basis') if facility else
             disaster_costs.basis(disaster_costs.district(game, state, key, cost_cache), state.officers[actor].profile))
    crop = price['crop'] if price else regional_hazards.crop_percent(state, key, (state.year, state.month))
    timers = seismic_damage.sites(state).get(key, {}).get('timers', {})
    waiting = recovery.get('waiting', 0)
    free = strategic_granary.available(state, city)
    # Protect one month of residents' and troops' rations. For major crop
    # failures, build a second buffer proportional to the expected loss.
    places = recovery.get('places', 0)

    def extra_rations(people):
        return (city_economy.civilian_grain(district['population'] + people, row['town'], state=state)
                - city_economy.civilian_grain(district['population'], row['town'], state=state))

    target = monthly + (monthly * crop + 99) // 100 + places + extra_rations(places)
    base = dict(city=key, actor=actor)

    def offer(kind, priority, *, payload=base, **details):
        if price and kind in ('relieve_city', 'improve_prevention', 'develop_land'):
            details['cost_basis'] = price
        return dict(kind=kind, city=key, payload=payload, books=command_books.cost(kind),
                    priority=priority, **details)

    outbreak = epidemics.active(state, key)
    if outbreak:
        for action in ('care','isolate'):
            if epidemics.can_order(state, key, action):
                priority = 105 if action == 'care' and outbreak['level'] >= 3 else 94 if action == 'isolate' else 90
                yield offer('epidemic_response', priority, payload=dict(base, action=action),
                            gold=epidemics.PRICES[action], level=outbreak['level'])
    if free < target:
        trade = (facility['trade']['buy'] if facility else
                 facilities._trade_quote(game, state, city, row['town'], 'buy', seats=seats))
        batch = trade['batch_grain']
        count = min(trade['max_batches'], (target-free+batch-1)//batch)
        if count:
            buy = dict(base, direction='buy', batches=count)
            if 'price_token' in trade:
                buy['price_token'] = trade['price_token']
            yield offer('trade_grain', 110 if free < monthly else 80, payload=buy,
                        grain=count*batch, gold=count*trade['rate'], free=free, target=target, crop=crop)
    grain = recovery.get('grain', 0)
    fee = recovery.get('relief_gold', 0)
    if grain and price:
        fee = (recovery['relief_quotes'][str(actor)]['gold'] if facility else disaster_costs.relief(grain, price))
    if grain and city.gold >= fee and free-grain >= monthly + extra_rations(grain):
        yield offer('relieve_city', 100 if 'water' in timers else 90, grain=grain, waiting=waiting, **({'gold': fee} if fee else {}))
    # Weather alone can reduce the harvest without injuring anyone.
    # Don't turn a small crop loss into routine spending on pre-existing wounds.
    if patient is not None:
        officer = state.officers[patient]
        serious = officer.health*2 < officer.profile.health_max
        fee = facilities._rule(game, 'medical_gold')
        if city.gold >= fee and (serious or waiting or timers or recovery.get('repair')):
            yield offer('treat_officer', 95 if serious else 65,
                        payload=dict(base, officer=patient), gold=fee,
                        health=officer.health, maximum=officer.profile.health_max)
    if recovery.get('repair') and city.gold >= recovery['gold']:
        yield offer('rebuild_city', 85 if 'embers' in timers else 70, gold=recovery['gold'],
                    damage=min(recovery['damage'], recovery['repair']),
                    wall=recovery.get('wall', 100), wall_after=recovery.get('wall_after', 100))
    if row['damage']:
        prevention = (facility['prevention_quotes'][str(actor)] if facility else
                      facilities._prevention_quote(game, city, row, state.officers[actor], price))
        if prevention['can_prevent']:
            yield offer('improve_prevention', 60, damage=row['damage'],
                        gold_min=prevention['gold_min'], gold=prevention['gold_max'],
                        after_min=prevention['damage_min'], after_max=prevention['damage_max'])
    # Keep relief stocks for current residents. No speculative growth
    # while there are still unplaced households or a food shortage.
    if free < monthly:
        return
    bonus = None
    for kind, field in city_development.actions(state).items():
        if field == 'population' and (waiting or free < target):
            continue
        if district[field] >= district['baseline'][field]:
            continue
        if catalog:
            quote = catalog['city_development']['cities'][key]['actor_quotes'][str(actor)][kind]
        else:
            if bonus is None:
                bonus = city_development._governor_bonus_percent(game, state, city, absent=absent)
            quote = city_development._quote(game, state, city, actor, kind, city.owner, bonus, absent=absent,
                                             cost_cache=cost_cache)
        if quote['eligible'] and quote['gain_max']:
            if field == 'population' and free < monthly + extra_rations(quote['gain_max']):
                continue
            yield offer(kind, {'land': 45, 'industry': 40, 'population': 35}[field], gold_min=quote['gold_min'],
                        gold=quote['gold_max'], before=district[field], baseline=district['baseline'][field],
                        gain_min=quote['gain_min'], gain_max=quote['gain_max'])


def _plans(game, state, owners, catalog=None):
    keys = sorted(k for k in _affected(state) if k in state.cities and state.cities[k].owner in owners)
    if not keys:
        return []
    if catalog:
        absent = seats = None
        balances = catalog['city_grain_balance']
    else:
        absent = game._march_ids(state) | facilities._battle_ids(state)
        seats = public_granary.headquarters(game, state)
        upkeep = city_economy.garrison_grain(game, state, absent=absent)
    items = []
    with strategic_granary.quote_commitments(state):
        for key in keys:
            if catalog:
                monthly = balances[key]['upkeep'] + balances[key]['civilian']
            else:
                population = state.extension['city_development']['cities'][key]['population']
                town = state.extension['facilities']['cities'][key]['town']
                monthly = upkeep[key] + city_economy.civilian_grain(population, town, state=state)
            items.extend(_city_orders(game, state, state.cities[key], monthly, absent, seats, catalog))
    return items


def _rank(item):
    return (-item['priority'], -item.get('waiting', 0), -item.get('crop', 0),
            item.get('health', 0), -item.get('damage', 0), item['city'], item['kind'])


def player_view(game, state, catalog=None):
    owner = state.player
    if owner == 'observer' or not facilities._ready(state, owner):
        return None
    if not command_books.can_spend(state, owner):
        return None
    if catalog is None:
        from . import domestic, seismic_field
        post = state.extension.get('domestic', {}).get('factions', {}).get(owner)
        if not post or post['civil'] not in domestic._available(
                state, owner, domestic._owned_ids(state, owner), domestic._away_officers(game, state)):
            return None
        field = seismic_field.view(game, state)
    else:
        post = catalog['domestic']['factions'].get(owner)
        if not post or not post['civil_active']:
            return None
        field = catalog['map_field']
    items = _plans(game, state, {owner}, catalog)
    # Only one offer per blocked road even when several units are queued.
    seen = set()
    for unit in field['units']:
        block = unit['block']
        if (unit['owner'] != owner or not unit['can_order'] or not unit['depot'] or not block
                or not block['current'] or block['piece'] in seen):
            continue
        seen.add(block['piece'])
        items.append(dict(kind='field_response', priority=88, city=unit['depot'],
                          books=command_books.cost('rebuild_city'), gold=field['price'],
                          origin=unit['origin'], target=unit['target'], turns=block['turns'],
                          payload=dict(kind=unit['kind'], unit=unit['unit'], action='repair')))
    if items:
        for row in items:
            # Identify the offer across refreshes without accepting client order payloads.
            p = row['payload']
            row['id'] = '/'.join(str(x) for x in (row['city'], row['kind'], p.get('action', ''),
                                  p.get('kind', ''), p.get('unit', ''), p.get('actor', ''), p.get('officer', '')))
        return dict(civil=post['civil'], remaining=command_books.remaining(state, owner),
                    items=sorted(items, key=_rank))


def adopt(game, state, payload):
    """One city-phase transaction. Campaign.command discards the candidate on any failed order."""
    ids = payload.get('ids')
    if (not enabled(state) or set(payload) != {'ids'} or not isinstance(ids, list)
            or not 1 <= len(ids) <= command_books.MAXIMUM or not all(isinstance(i, str) for i in ids)
            or len(set(ids)) != len(ids)):
        raise GameError('無法執行此救災命令。')
    # Rebuild once per command under the campaign lock. Never reuse the previous
    # command's roster, stocks, routes, treatment targets or disaster quotes.
    current = player_view(game, state)
    wanted = set(ids)
    orders = [r for r in current['items'] if r['id'] in wanted] if current else []
    if len(orders) != len(ids):
        raise GameError('道路、隊伍或命令書已變動，請重新查看災情。')
    command_books.require(state, state.player, sum(o['books'] for o in orders))
    for order in orders:
        kind, params = order['kind'], order['payload']
        if kind == 'field_response':
            from . import seismic_field
            seismic_field.execute(game, state, params)
        elif kind in city_development.ACTIONS:
            game._development_command(kind)(state, params)
        else:
            game._facility_command(kind)(state, params)


def run_ai(game, state):
    """Called only at fresh AI queue entry. Existing road assistance runs at refresh."""
    if state.phase != 'ai' or state.extension['ai_queue'] or not enabled(state):
        return
    limits = {}
    for owner in state.extension['command_books']['factions']:
        if owner == state.player or not facilities._ready(state, owner):
            continue
        available = command_books.remaining(state, owner)
        if available:
            limits[owner] = max(1, min(3, available//3))
    acted = set()
    for order in sorted(_plans(game, state, limits), key=_rank):
        key, kind = order['city'], order['kind']
        owner = state.cities[key].owner
        if key in acted or not limits[owner] or not command_books.can_spend(state, owner, kind):
            continue
        # No order moves staff or spends another city's resources. The live
        # service rechecks ownership, supply promises, price and the shared book.
        if kind in city_development.ACTIONS:
            city_development.execute(game, state, dict(order['payload'], kind=kind), owner)
        else:
            game._facility_command(kind, owner=owner)(state, order['payload'])
        limits[owner] -= 1
        acted.add(key)
