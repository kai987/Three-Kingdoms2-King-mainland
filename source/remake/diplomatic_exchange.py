"""Binding bilateral agreements. Quotes have the lifetime of one view or order."""

from . import grain_rotation
from collections import Counter

from . import (city_economy, command_books, diplomacy, diplomatic_terms as terms, friendly_trade, grain_units,
               households, marriage_negotiation as marriage, officer_bonds, officer_relations,
               public_granary, strategic_granary, transport_capacity, treasures)
from .errors import GameError
from .officers import deserialize_officer_ref

RESOURCES = terms.RESOURCES
SIDE = {'cities', 'officer', 'prisoner', *RESOURCES}
COST = dict(none=0, alliance=marriage.PACT_COST, marriage=0,
            marriage_alliance=marriage.PACT_COST, expedition=18)


def require(ok, message='交涉條件已變更，請重新選擇。'):
    if not ok:
        raise GameError(message)


def _wallet(game, state, city, seats, away):
    stock = friendly_trade._wallet(game, state, city, seats)
    stock['grain'] = min(stock['grain'], transport_capacity.current_grain(state, city))
    if city.owner != state.player:
        # Never advertise the last treasure, operating cash or two months of rations.
        stock['gold'] = max(0, stock['gold'] - friendly_trade.CASH_FLOOR)
        stock['treasure'] = max(0, stock['treasure'] - 1)
        policy = state.extension.get('logistics', {}).get('cities', {}).get(city.id, {}).get('policy', {})
        floor = policy.get('reserve_grain', 0)
        if game.catalog.data.get('calendar_rules'):
            data = state.extension.get('city_development', {}).get('cities', {}).get(city.id, {})
            monthly = city_economy.civilian_grain(data.get('population', 0),
                city_economy.town_level(game, state, city.id), state=state)
            troops = sum(state.officers[i].troops for i in city.roster.officer_ids if i not in away)
            monthly += city_economy.garrison_grain_cost(game.catalog.data, city.id, state.year, state.month,
                                                       troops, city.reserves)
            floor = max(floor, monthly * 2)
        stock['grain'] = max(0, min(stock['grain'], city.grain - floor))
    return stock


def board(game, state, away, targets, hostile):
    """Group once, never per candidate pair. Do not retain mutable campaign objects."""
    player = state.player
    owners = {player: dict(cities={}, officers=[], prisoners=[])}
    factors = terms.political_terms(state, hostile)
    for row in targets:
        target = row['id']
        if target in state.extension['pending_succession']:
            continue
        owners[target] = dict(cities={}, officers=[], prisoners=[],
                              **factors[target],
                              marriage_alliance=not diplomacy._rupture_now(state, diplomacy._pair(player, target)),
                              resistance=max(4, 12 + (50 - row['score']) // 5))
        row['actions']['bargain'] = True
    seats = public_granary.headquarters(game, state)
    counts = Counter(c.owner for c in state.cities.values())
    leaders = state.extension['leaders']
    for owner, row in owners.items():
        row['owned'] = marriage._owned(state, leaders[owner]) if owner in leaders else []
    cap = game.catalog.rules.city_officer_capacity
    units = dict(gold=marriage.GOLD, grain=marriage.GRAIN * grain_units.scale(), treasure=1)
    with strategic_granary.quote_commitments(state):
        for city in state.cities.values():
            owner = city.owner
            if owner not in owners:
                continue
            ids = city.roster.officer_ids
            land = terms.land_value(state, city) if counts[owner] > 1 else None
            owners[owner]['cities'][city.id] = dict(count=len(ids), room=cap-len(ids), points=land,
                items=list(marriage._inventory(game, state, city, away)),
                **_wallet(game, state, city, seats, away))
            for officer in diplomacy._envoys(state, city, away):
                key = officer.runtime_id
                if key != leaders.get(owner) and officer.faction_id == owner:
                    owners[owner]['officers'].append(dict(id=key, name=game.person_name(state, key),
                        city=city.id, points=marriage.value(officer)))
    for ref, row in diplomacy._section(state, 'prisoners').items():
        captor, origin = row['captor'], row['origin']
        if player in (captor, origin) and captor in owners and origin in owners:
            key = deserialize_officer_ref(ref, game.catalog.rules)
            owners[captor]['prisoners'].append(dict(id=key, origin=origin, city=row['city'],
                name=game.person_name(state, key), points=max(1, marriage.value(state.officers[key]) // 2)))
    return dict(owners=owners, units=units, costs=COST.copy(), turns=marriage.PACT_TURNS,
                wedding_fee=households.COSTS['treaty'], wedding_resistance=marriage.RESISTANCE,
                treasure_points=terms.TREASURE)


def _person(rows, key):
    if key is not None:
        require(type(key) in (int, str))
        member = next((row for row in rows if row['id'] == key), None)
        require(member)
        return member


def _side(board, party, home, other, offer, fee=0):
    require(set(offer) - {'overflow', 'pool', 'equipment'} == SIDE and type(offer.get('pool', False)) is bool)
    city = party['cities'][home.id]
    destination = board['owners'][other.owner]['cities'][other.id]
    land = offer['cities']
    points = sum(party['cities'][key]['points'] for key in land)
    officer = _person(party['officers'], offer['officer'])
    prisoner = _person(party['prisoners'], offer['prisoner'])
    require(not prisoner or prisoner['origin'] == other.owner)
    points += sum(p['points'] for p in (officer, prisoner) if p)
    token = offer.get('equipment', '')
    require(type(token) is str)
    item = None
    if token:
        item = next((x for x in city['items'] if x['token'] == token), None)
        require(item and f"{item['slot']}:{item['item']}" not in board['owners'][other.owner]['owned'],
                '裝備無法交付或收方君主已有相同裝備。')
        points += item['points']
    for k, unit in board['units'].items():
        n = offer[k]
        require(type(n) is int and 0 <= n <= destination[k+'_room'] and n % unit == 0,
                '交割數量或接收空間不足。')
        points += n // unit * (board['treasure_points'] if k == 'treasure' else 1)
    space = city['room'] + int(bool(officer and officer['city'] == home.id))
    return points, space, officer, prisoner, terms.payment(party['cities'], home.id, offer, fee), item


def _wedding(game, state, away, data, other, hostile):
    keys = data['spouses']
    require(type(keys) is list and len(keys) == 2 and all(type(k) in (int, str) for k in keys))
    require(households.FIELD in state.extension)
    people = {p['key']:p for p in households._candidates(game, state, away=away, hostile=hostile) if p.get('dynasty')}
    a, b = (people.get(k) for k in keys)
    require(a and b and a['owner'] == state.player and b['owner'] == other and households._compatible(a, b),
            '宗室人選不符合聯姻資格。')
    husband = b if a['female'] else a
    require(husband['wife'] == data['secondary'] and (not husband['wife'] or
            (husband.get('ruler') and husband['used'] < husband['limit'])))
    for person, side in ((a, 'give'), (b, 'take')):
        require(person['key'] != data[side]['officer'],
                '聯姻雙方留在原勢力，不可同時移交本人。')
    return a, b


def _expedition(game, state, owner, objective):
    from .strategic_ai import StrategicAI
    ai = StrategicAI(game, state)
    marches = state.extension['travel']['marches']
    used = sum(m['kind'] == 'attack' and m['owner'] == owner and m['departure_turn'] == state.turn for m in marches)
    require(used < ai.attack_slots(owner) and command_books.can_spend(state, owner, 'depart'),
            '盟軍本旬無可用出兵名額或命令書。')
    for source in ai.attack_approaches(owner).get(objective.id, ()):
        if not command_books.can_depart(state, source.id):
            continue
        option = ai.attack_option(source, objective)
        if not option or option['survivors'] < ai.attack_requirement(objective):
            continue
        ids = option['officers']
        budget = ai.war_budget(source, objective, ids, option['quote'])
        if budget is not None and not budget['can_depart']:
            continue
        ai.issue_attack(source, objective, ids, option['mode'], budget, commissioned=True)
        return
    raise GameError('盟軍目前沒有可安全出征的部隊，請檢查兵力、補給與路線。交涉未成交。')


def settle(game, state, home, other_cities, envoy, data, option, away, hostile):
    """Run only on Campaign.command's transactional state. Any failed sortie aborts the whole order."""
    target, pact = option['id'], data['pact']
    require(type(data['risk']) is bool and type(pact) is str and pact in COST and type(data['partner_city']) is str
            and type(data['secondary']) is bool and type(data['attack_city']) is str)
    other = next((c for c in other_cities if c.id == data['partner_city']), None)
    require(other and target not in state.extension['pending_succession'])
    wedding = pact in ('marriage', 'marriage_alliance')
    alliance = pact in ('alliance', 'marriage_alliance')
    if alliance:
        eligible = (not diplomacy._rupture_now(state, diplomacy._pair(home.owner, target))
                    if wedding else option['actions']['alliance'])
        require(eligible and not option.get('conflict'), '目前無法締結同盟。')
    if pact == 'expedition':
        require(option['actions']['request_attack'] and data['attack_city'] in option['attack_cities'])
    else:
        require(not data['attack_city'])
    board_now = board(game, state, away, [option], hostile)
    parties = board_now['owners']
    give, take = data['give'], data['take']
    kept = {}
    for seat, offer in ((home, give), (other, take)):
        require(type(offer) is dict)
        cities = parties[seat.owner]['cities']
        terms.check_land(offer.get('cities'), cities)
        kept[seat.owner] = terms.remaining(cities, offer['cities'], seat.id)
    home, other = state.cities[kept[home.owner][0]], state.cities[kept[target][0]]
    fee = board_now['wedding_fee'] if wedding else 0
    require('pool' not in take)
    paid, own_room, outgoing, release, own_debits, gift = _side(board_now, parties[home.owner], home, other, give, fee)
    price, their_room, incoming, recover, other_debits, receipt = _side(board_now, parties[target], other, home, take)
    require(give['officer'] != envoy and not any(give[k] and take[k] for k in RESOURCES))
    require(pact != 'none' or (paid and price) or any((give['cities'], take['cities'], outgoing, incoming, release, recover)),
            '請指定要交換的物資、人員、城池或外交條款。')
    require(own_room >= bool(incoming) + bool(recover) and their_room >= bool(outgoing) + bool(release),
            '交割城沒有足夠名額接收武將、歸俘和撤防人員。')
    for seat, offer, arrivals in ((home, give, bool(incoming)+bool(recover)), (other, take, bool(outgoing)+bool(release))):
        cities = parties[seat.owner]['cities']
        overflow = (arrivals + sum(cities[k]['count'] for k in offer['cities'])
                    - sum(cities[k]['room'] for k in kept[seat.owner]) - int(offer['officer'] is not None))
        terms.check_overflow(offer, overflow)
    partner = parties[target]
    score = paid - price - COST[pact]
    if wedding:
        a, b = _wedding(game, state, away, data, target, hostile)
        score += marriage.political_score(partner, a, b, officer_bonds.score(state, a['key'], b['key']))
    else:
        require(data['spouses'] == [] and not data['secondary'])
        score -= partner['resistance'] + max(0, partner['gap'] // 2)
    if not terms.accept(state, paid, score, data['risk']):
        return False
    if wedding:
        households._couple(game, state, a, b, 'treaty', data['secondary'])
        if alliance:
            state.extension[households.FIELD]['couples'][-1]['agreement'] = 'alliance'
        diplomacy._change_relation(state, home.owner, target, 5)
    if alliance:
        diplomacy.reconcile_treaty(state, home.owner, target, duration=marriage.PACT_TURNS)
    terms.wedding_debit(state, home, terms.wedding_cost(parties[home.owner]['cities'][home.id], fee))
    shipments = {other.id: terms.debit(state, own_debits), home.id: terms.debit(state, other_debits)}
    for item, recipient in ((gift, target), (receipt, home.owner)):
        if item:
            marriage._gift(state, item, state.officers[state.extension['leaders'][recipient]])
    sides = ((home, other, give, outgoing, release), (other, home, take, incoming, recover))
    # Vacate both seats first, so a full-for-full swap requires no temporary slot.
    for source, dest, offer, member, prisoner in sides:
        dest.gold += offer['gold']
        grain_rotation.deposit(state, dest, shipments[dest.id])
        dest.grain += offer['grain']
        treasures.credit(state, dest.id, offer['treasure'])
        if member:
            city = state.cities[member['city']]
            city.roster.officer_ids.remove(member['id'])
            officer = state.officers[member['id']]
            city.reserves += officer.troops
            officer.troops = 0
    for source, dest, offer, member, prisoner in sides:
        for person in (member, prisoner):
            if person:
                key = person['id']
                officer = state.officers[key]
                if person is prisoner:
                    record = diplomacy._section(state, 'prisoners').pop(str(key))
                    officer.loyalty = record['loyalty']
                else:
                    officer.loyalty = min(65, officer.loyalty)
                dest.roster.officer_ids.append(key)
                officer.faction_id = dest.owner
                officer_relations.apply(game, state, key)
                state.extension['officer_actions'][str(key)] = state.turn
    if give['cities'] or take['cities']:
        fixed = [envoy, *data['spouses'], give['officer'], give['prisoner'], take['officer'], take['prisoner']]
        for source, dest, offer, _, _ in sides:
            terms.cede(game, state, offer['cities'], kept[source.owner], dest.owner, offer, fixed)
        game._prune_marches(state)
        game._reconcile_factions(state)
    if pact == 'expedition':
        _expedition(game, state, target, state.cities[data['attack_city']])
    game._note(state, f'外交交涉 · {game.faction_name(state, target)} · 評分 {score:+d} · 成交')
    return True
