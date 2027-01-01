"""Friendly trade. Only the stage 21 grain contract survives as physical cargo."""
from . import grain_rotation
from . import (agriculture, grain_delivery, command_books, diplomacy, diplomacy_envoys, dynamic_diplomacy,
               facilities, grain_market, grain_relief, historical_campaigns,
               public_granary, strategic_granary, treasures)
from .errors import GameError

FIELDS = {'resource', 'direction', 'partner_city', 'rate', 'batches'}
CASH_FLOOR = 500
MAX_LOTS = {'grain': 100, 'treasure': 3}


def _reachable(graph, state, origin, permitted):
    """Walk from the trade counter to all available cities, once per direction."""
    seen, todo = {origin}, [origin]
    for key in todo:
        for other, _ in graph.get(key, ()):
            if other not in seen and state.cities[other].owner in permitted:
                seen.add(other)
                todo.append(other)
    return seen


def _wallet(game, state, city, seats):
    stock = strategic_granary.available(state, city) if strategic_granary.enabled(state) else city.grain
    count = treasures.count(state, city.id)
    room = treasures.CITY_CAP - count if city.id in state.extension.get('treasury', {}).get('cities', {}) else 0
    return dict(gold=city.gold, grain=stock, treasure=count, gold_room=facilities.LIMIT-city.gold,
                grain_room=public_granary.room(game, state, city, seats), treasure_room=room)


def _prices(game, state, city):
    town = state.extension['facilities']['cities'][city.id]['town']
    # Use the counterparty's local seasonal prices. Keep a spread even when
    # both sides of the local market quote the same price.
    buy = facilities.market_rate(game, town, 'buy', state.month, state=state, city=city.id)
    sell = facilities.market_rate(game, town, 'sell', state.month, state=state, city=city.id)
    treasure = treasures.RULES['sell_gold_per_treasure']
    return {'buy': {'grain': buy + 1, 'treasure': treasure + 20},
            'sell': {'grain': min(buy, sell), 'treasure': treasure + 5}}


def offers(game, state, owner, origins, targets, *, roads=None, hostile=None, aid_stocks=None):
    if grain_delivery.FIELD in state.extension:
        with agriculture.reading_duty(game,state), strategic_granary.quote_commitments(state):
            return _offers(game,state,owner,origins,targets,roads=roads,hostile=hostile,aid_stocks=aid_stocks)
    return _offers(game,state,owner,origins,targets,roads=roads,hostile=hostile,aid_stocks=aid_stocks)


def _offers(game, state, owner, origins, targets, *, roads=None, hostile=None, aid_stocks=None):
    """Read-only. Share routes, stock and headquarters only inside this snapshot."""
    if not origins or not targets:
        return {}
    friends = [key for key in targets if key not in (owner, 'neutral', state.player)
               and key not in state.extension['pending_succession']
               and diplomacy.effective_relation(state, owner, key) >= diplomacy.NORMAL
               and not diplomacy._rupture_now(state, diplomacy._pair(owner, key))]
    if not friends:
        return {}
    if hostile is None:
        _, hostile = diplomacy.active_conflicts(state)
    incoming = roads if roads is not None else diplomacy_envoys._roads(game, state)
    outgoing = {}
    # A trade route can only reach a first foreign counter via our own,
    # neutral or allied cities. Screen all candidates in one undirected pass,
    # then verify actual direction and mutual transit per surviving partner.
    adjacent = {}
    for end, links in incoming.items():
        for start, distance in links:
            outgoing.setdefault(start, []).append((end, distance))
            adjacent.setdefault(start, set()).add(end)
            adjacent.setdefault(end, set()).add(start)
    allies = {other for other in game.catalog.factions if historical_campaigns.allied(state, owner, other)}
    by_owner = {}
    for city in state.cities.values():
        by_owner.setdefault(city.owner, []).append(city)
    accessible = allies | {owner, 'neutral'}
    seen, todo, frontier = set(origins), list(origins), set()
    for key in todo:
        for neighbor in adjacent.get(key, ()):
            if neighbor in seen:
                continue
            seen.add(neighbor)
            holder = state.cities[neighbor].owner
            frontier.add(holder)
            if holder in accessible:
                todo.append(neighbor)
    seats = public_granary.headquarters(game, state)
    wallets = {key: _wallet(game, state, state.cities[key], seats) for key in origins}
    batch = facilities._rule(game, 'trade_batch_grain')
    stage = state.extension.get(grain_delivery.FIELD,0)
    if stage:
        from . import industry
        pool = industry.pool(state)
        balances = grain_delivery.snapshot(game,state,pool)
        for key, wallet in wallets.items():
            wallet['grain_room'] = balances(state.cities[key])['room']
        if stage==2:
            holds, labor = grain_delivery.trade_batch(game,state,pool)
    results = {}
    for partner in friends:
        if partner not in frontier or (owner, partner) in hostile or (partner, owner) in hostile:
            continue
        permitted = {owner, partner, 'neutral'}
        permitted.update(key for key in allies if historical_campaigns.allied(state, partner, key))
        reachable = {key: {direction: _reachable(graph, state, key, permitted)
                           for direction, graph in (('buy', incoming), ('sell', outgoing))}
                     for key in origins}
        reachable_ids = set().union(*(places for paths in reachable.values() for places in paths.values()))
        markets = [c for c in by_owner.get(partner, ()) if c.id in reachable_ids]
        if not markets:
            continue
        stocks = grain_relief.allied_stocks(game, state, partner)
        if aid_stocks is not None:
            aid_stocks[partner] = stocks
        surplus = {c.id: n for n, c in stocks}
        needs = grain_relief.forecasts(game, state, partner)
        compact = dynamic_diplomacy.remaining(state, 'commerce', owner, partner)
        rows = []
        for market in sorted(markets, key=lambda c: c.id):
            there = _wallet(game, state, market, seats)
            there['gold'] = max(0, market.gold - CASH_FLOOR)
            there['grain'] = min(there['grain'], surplus.get(market.id, 0))
            there['treasure'] = max(0, there['treasure'] - 1)
            # The AI replenishes at most two months of food or three treasures.
            need = needs.get(market.id)
            missing = 2 * need.monthly - market.grain if need else 0
            if stage:
                booked = balances(market)
                missing -= booked['incoming']
                there['grain_room'] = booked['room']
            there['grain_room'] = min(there['grain_room'], max(0, missing))
            there['treasure_room'] = min(there['treasure_room'], max(0, 3 - treasures.count(state, market.id)))
            if need and need.zero_in is not None:
                there['treasure_room'] = 0
            prices = _prices(game, state, market)
            if compact:
                prices['buy']['grain'] -= 1
                prices['buy']['treasure'] -= 5
            for key, here in wallets.items():
                for direction, rates in prices.items():
                    if market.id not in reachable[key][direction]:
                        continue
                    buyer, seller = (here, there) if direction == 'buy' else (there, here)
                    for resource, rate in rates.items():
                        if stage==2 and resource=='grain':
                            routed = grain_delivery.counter(game,state,pool,state.cities[key],market,
                                direction,there['grain'],there['grain_room'],holds,labor)
                            if routed:
                                rows.append(routed)
                            continue
                        size = batch if resource == 'grain' else 1
                        limit = min(MAX_LOTS[resource], buyer['gold']//rate, seller['gold_room']//rate,
                                    seller[resource]//size, buyer[resource+'_room']//size)
                        if limit > 0:
                            rows.append(dict(city=key, partner_city=market.id, direction=direction,
                                             resource=resource, rate=rate, size=size, maximum=limit))
        if rows:
            results[partner] = rows
    return results


def settle(game, state, city, target, payload):
    lots = payload['batches']
    if (type(lots) is not int or lots <= 0 or type(payload['rate']) is not int
            or any(type(payload[key]) is not str for key in ('direction', 'resource', 'partner_city'))):
        raise GameError('交易數量或報價無效。')
    if state.extension.get(grain_delivery.FIELD)==2 and payload['resource']=='grain':
        if payload['partner_city'] not in state.cities:
            raise GameError('交易城池無效。')
        return grain_delivery.contract(game,state,city,target,payload)
    rows = offers(game, state, city.owner, [city.id], [target]).get(target, ())
    quote = next((row for row in rows if all(payload[k] == row[k] for k in FIELDS - {'batches'})), None)
    if not quote or lots > quote['maximum']:
        raise GameError('交易條件已變更，請重新確認報價。')
    market = state.cities[quote['partner_city']]
    buyer, seller = (city, market) if quote['direction'] == 'buy' else (market, city)
    amount, price = lots * quote['size'], lots * quote['rate']
    if quote['resource'] == 'grain':
        grain_rotation.move(state, seller, buyer, amount)
        seller.grain -= amount
        buyer.grain += amount
        label = '糧'
    else:
        treasures.debit(state, seller.id, amount)
        treasures.credit(state, buyer.id, amount)
        label = '寶'
    buyer.gold -= price
    seller.gold += price
    dynamic_diplomacy.record_trade(state, city.owner, target)
    game._note(state, f'{game.faction_name(state, seller.owner)} → {game.faction_name(state, buyer.owner)}'
                      f'　{label} {amount} ／ 金 {price}')


def emergency_purchase(ai, owner, shortages):
    """Try once after internal relief. Never make the human an automatic seller."""
    state, game = ai.state, ai.game
    if (state.phase != 'ai' or owner == state.player
            or not command_books.can_spend(state, owner, 'diplomacy')
            or owner in state.extension['pending_succession']
            or any(row['kind'] == 'diplomacy' for row in state.extension['command_books']['factions'][owner]['orders'])):
        return False
    routed = state.extension.get(grain_delivery.FIELD)==2
    deadlines = (0, 1, 2, 3) if routed else (0, 1)
    urgent = [key for key, forecast in shortages.items()
              if forecast.zero_in in deadlines and state.cities[key].gold > CASH_FLOOR
              and (routed and forecast.zero_in>1 or grain_market.available(state, key, 'buy') == 0)]
    if not urgent:
        return False
    travelling = game._march_ids(state)
    envoys = {key: people[0].runtime_id for key in urgent
              if (people := diplomacy._envoys(state, state.cities[key], travelling))}
    choices = []
    for target, rows in offers(game, state, owner, envoys, sorted(game.catalog.factions)).items():
        for row in rows:
            if row['resource'] != 'grain' or row['direction'] != 'buy':
                continue
            key, rate, size = row['city'], row['rate'], row['size']
            forecast = shortages[key]
            need = getattr(forecast, 'first_missing', None)
            if routed or need is None:
                # first_missing describes today's meal only. For early dispatch
                # buy against the first projected gap, after committed cargo.
                deadline = max(1, forecast.zero_in) if routed else 1
                need = sum(gap for turn, gap in forecast.gaps if turn == deadline)
            lots = min(row['maximum'], (state.cities[key].gold-CASH_FLOOR)//rate, (need+size-1)//size)
            if routed:
                while lots > 0:
                    quote = row['shipping'][lots-1]
                    if (quote['turns'] <= max(1, deadline-1)
                            and rate*lots+quote['fee'] <= state.cities[key].gold-CASH_FLOOR):
                        break
                    lots -= 1
            if lots > 0:
                order = dict(action='trade', city=key, target=target, envoy=envoys[key],
                             resource='grain', direction='buy', partner_city=row['partner_city'],
                             rate=rate, batches=lots)
                if routed:
                    order['shipping'] = quote
                cost = rate*lots+quote['fee'] if routed else rate
                choices.append(((max(0, need-lots*size), cost, -need, key, target, row['partner_city']), order))
    if not choices:
        return False
    order = min(choices, key=lambda item: item[0])[1]
    diplomacy.execute(game, state, order, owner)
    for key in (owner, order['target']):
        ai.economy_plans.pop(key, None)
        ai.grain_outlooks.pop(key, None)
    return True
