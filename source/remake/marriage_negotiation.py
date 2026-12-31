"""One live quote per family view or order. No save-side prices or random rolls."""
from . import grain_rotation, marriage_lineage
from collections import defaultdict

from . import (battle_command, diplomacy, diplomatic_terms as prices, equipment, grain_units, officer_bonds, officer_relations,
               public_granary, strategic_granary, succession, transport_capacity, treasures, women_debut)
from .errors import GameError
from .officers import deserialize_officer_ref, transfer_officers
from .strategy import check

GOLD = prices.GOLD
GRAIN = prices.GRAIN
RESISTANCE = 55
PACT_COST = 12
PACT_TURNS = 36
# Named signature officers get the same premium as other exceptional officers.
SIGNATURES = frozenset(f'san14-candidate-{n:04}' for n in (987, 565, 769, 557))
# Ma Teng and Ma Dai belong to the same house. The general relation index
# records Ma Chao's father and cousin separately. Do not infer a parent for
# Ma Dai or treat every cousin of a child as a paternal relative.
MA_HOUSE = frozenset(('san14-candidate-0771', 'san14-candidate-0766'))


def value(officer):
    p = officer.profile
    stats = (battle_command.rating(officer), p.martial_strength, p.intellect, p.politics or 50, p.virtue)
    premium = 25 if max(stats) >= 95 or officer.person_id in SIGNATURES else 0
    return 5 + sum(stats) // 25 + premium


def dynasties(game, state, owners, locations, live_parents=None):
    """Political marriage only. Direct sworn ties do not confer succession rights."""
    leaders = state.extension['leaders']
    rosters = defaultdict(set)
    for city in state.cities.values():
        if city.owner in owners:
            rosters[city.owner].update(city.roster.officer_ids)
    for ref in state.extension.get(women_debut.FIELD, {}):
        key = int(ref)
        owner = locations[key].owner
        if owner in owners:
            rosters[owner].add(key)
    adopted = defaultdict(set)
    if live_parents is None:
        live_parents = officer_bonds.adoptive_parents(state)
    for child, parent in live_parents.items():
        adopted[parent].add(child)
    for parent, child in marriage_lineage.ADOPTIONS:
        adopted[parent].add(child)
    policy = officer_relations.policy()
    for row in (*policy['records'], *policy['exceptions']):
        if row['kind'] == 'adopted' and row.get('start_year', 1) <= state.year <= row.get('end_year', 400):
            adopted[row['ruler_id']].add(row['person_id'])
    index = succession.family_index(state)
    # Extend this proposal's index once. Reference-only ancestors may connect
    # two officers, but only current residents can appear in the candidate list.
    parents, descendants, ties = index
    for kind, first, second in marriage_lineage.BLOOD:
        if kind == 'parent_child':
            parents[second].add(first)
            descendants[first].add(second)
        else:
            ties[kind][first].add(second)
            ties[kind][second].add(first)
    social = officer_bonds.graph(state)
    result = {}
    for owner, ids in rosters.items():
        leader = leaders.get(owner)
        if leader not in state.officers:
            continue
        result[leader] = ('ruler', 12)
        for key, degree in succession.family_priorities(state, leader, ids, index=index).items():
            result[key] = ('close', 6) if degree == 0 else ('kin', 2)
        ruler = state.officers[leader].person_id
        children = adopted[ruler]
        for key in ids:
            if key in result:
                continue
            person = state.officers[key].person_id
            if person in children:
                result[key] = ('adopted', 5)
            elif ruler in MA_HOUSE and person in MA_HOUSE:
                result[key] = ('kin', 2)
            elif social:
                edge = social['edges'].get(officer_bonds.pair(leader, key))
                if edge and edge['kind'] == 'sworn':
                    result[key] = ('sworn', 2)
            elif ruler in officer_bonds.SWORN_TRIO and person in officer_bonds.SWORN_TRIO:
                # Legacy households without a social ledger still know the preset.
                result[key] = ('sworn', 2)
        for key, date in succession.historical_order(game, state, owner, leader):
            if key in ids and (date is None or date <= (state.year, state.month)):
                result[key] = ('heir', 9)
                break
    return result


def partners(state, owner, active, locations):
    """Use original signatories, even after a move. Infer old split-house saves."""
    result = set()
    for row in active:
        pair = {row['owner'], row.get('partner')}
        if not row.get('partner') and row['kind'] in ('history', 'treaty'):
            pair.update(locations[k].owner for k in row['parents'] if locations.get(k))
            if row['kind'] == 'history' and row['owner'] == 'shu':
                pair.add('wu')
        if owner in pair:
            result.update(pair - {owner, None})
    return result


def recruits(game, state):
    """Only explicit custody or a documented collapse qualifies, never an inferred surname."""
    for key, row in diplomacy._section(state, 'prisoners').items():
        city = state.cities[row['city']]
        if row['captor'] == city.owner == state.player:
            yield deserialize_officer_ref(key, game.catalog.rules), city, row['origin'], 'prisoner'
    ended = set(state.extension['ended_factions'])
    free = state.extension['free_locations']
    for key, origin in diplomacy._section(state, 'displaced').items():
        if origin in ended and key in free:
            yield deserialize_officer_ref(key, game.catalog.rules), state.cities[free[key]], origin, 'displaced'


def _inventory(game, state, city, away):
    pool = state.extension.get('equipment')
    if not pool:
        return
    for key in city.roster.officer_ids:
        if key in away:
            continue
        officer = state.officers[key]
        reserve = pool['reserves'].get(officer.person_id, {})
        for slot in ('weapon', 'armor'):
            current = getattr(officer, slot + '_id')
            for ident in (current, *reserve.get(slot, ())):
                if not ident:
                    continue
                item = equipment.item(slot, ident)
                yield dict(token=f'{key}:{slot}:{ident}', donor=key, name=game.person_name(state, key),
                           slot=slot, item=ident, equipped=ident == current,
                           label=item['name_tc'], ja=item['name_ja'],
                           points=max(1, (item['price'] or 0) // GOLD, item['power']) +
                                  (15 if (slot, ident) in equipment.UNIQUE else 0))


def _owned(state, leader):
    person = state.officers[leader]
    reserve = state.extension.get('equipment', {}).get('reserves', {}).get(person.person_id, {})
    return [f'{slot}:{i}' for slot in ('weapon', 'armor')
            for i in (getattr(person, slot + '_id'), *reserve.get(slot, ()))]


def person_terms(officer, position):
    role, rank = position
    worth = value(officer)
    return dict(dynasty=True, ruler=role == 'ruler', role=role, standing=rank,
                merit=worth // 4, worth=worth, transfer=(worth + 1) // 2)


def political_score(realm, a, b, affinity):
    # Preserve interpersonal ties while keeping realm-level factors decisive.
    return (max(-15, min(15, affinity - 50)) + 50 - RESISTANCE
            + realm['diplomacy'] - realm['gap'] + realm['war']
            + a['standing'] - b['standing'] + a['merit'] - b['merit'])


def quote(game, state, candidates, away, fee, hostile):
    """Index transferable stock, seats and realm terms outside the pair loop."""
    player = state.player
    leaders = state.extension['leaders']
    seats = public_granary.headquarters(game, state)
    factors = prices.political_terms(state, hostile)
    cap = game.catalog.rules.city_officer_capacity
    cities, realms, land = {}, {}, {}
    with strategic_granary.quote_commitments(state):
        for city in state.cities.values():
            if city.owner == player:
                count = game._city_occupancy(state, city)
                land[city.id] = dict(count=count, room=cap-count, points=prices.land_value(state, city),
                    gold=city.gold, grain=transport_capacity.current_grain(state, city),
                    treasure=treasures.count(state, city.id))
    for person in candidates:
        if person.get('recruit'):
            person['owned'] = _owned(state, person['key'])
        if not person.get('dynasty'):
            continue
        owner = person['owner']
        city = state.cities[person['city']]
        if city.id not in cities:
            record = cities[city.id] = dict(room=cap - game._city_occupancy(state, city))
            if owner == player:
                stock = land[city.id]
                currency, amount = prices.wedding_cost(stock, fee)
                record.update(treasure=stock['treasure'], can_pay=stock[currency] >= amount,
                              gold=max(0, city.gold - (fee if currency == 'gold' else 0)),
                              grain=max(0, stock['grain'] - (amount if currency == 'grain' else 0)),
                              items=list(_inventory(game, state, city, away)))
            else:
                record.update(treasure=treasures.CITY_CAP-treasures.count(state, city.id),
                              gold=diplomacy.gift_space(game, state, city, 'gold'),
                              grain=public_granary.room(game, state, city, seats))
        if owner != player and owner not in realms:
            pact = not diplomacy._rupture_now(state, diplomacy._pair(player, owner))
            realms[owner] = dict(**factors[owner],
                                alliance=PACT_COST if pact else None, owned=_owned(state, leaders[owner]))
    return dict(gold=GOLD, grain=GRAIN * grain_units.scale(), resistance=RESISTANCE, duration=PACT_TURNS,
                cities=cities, realms=realms, land=land, treasure_points=prices.TREASURE, fee=fee)


def negotiate(state, a, b, terms, offer):
    check(a.get('dynasty') and (b.get('dynasty') or b.get('recruit')) and type(offer) is dict
          and set(offer) - {'overflow', 'pool'} in ({'direction', 'gold', 'grain', 'equipment', 'city'},
                             {'direction', 'gold', 'grain', 'treasure', 'equipment', 'cities', 'risk'}))
    direction, gold, grain = offer['direction'], offer['gold'], offer['grain']
    token = offer['equipment']
    keys = offer.get('cities', [offer['city']] if offer.get('city') else [])
    if 'city' in offer:
        check(type(offer['city']) is str)
    prices.check_land(keys, terms['land'])
    treasure = offer.get('treasure', 0)
    check(type(treasure) is int and type(offer.get('risk', False)) is bool)
    check(type(gold) is int and type(grain) is int and type(token) is str)
    recruit = direction == 'recruit'
    pooled = offer.get('pool', False)
    check(type(pooled) is bool and (not pooled or ('cities' in offer and not recruit)))
    check(recruit == bool(b.get('recruit')))
    own = terms['cities'][a['city']]
    other = own if recruit else terms['cities'][b['city']]
    realm = dict(diplomacy=0, owned=b['owned']) if recruit else terms['realms'][b['owner']]
    affinity = officer_bonds.score(state, a['key'], b['key'])
    score = affinity - RESISTANCE if recruit else political_score(realm, a, b, affinity)
    if recruit:
        check(not keys and not treasure and own['room'] > 0)
        score -= b['worth']
    elif direction == 'alliance':
        check(realm['alliance'] is not None)
        score -= realm['alliance']
    elif direction == 'receive':
        check(not b['ruler'] and (b.get('uncommissioned') or own['room'] > 0))
        score -= b['transfer']
    else:
        check(direction == 'send' and not a['ruler'] and (a.get('uncommissioned') or other['room'] > 0))
        score += a['transfer']
    check(0 <= treasure <= other['treasure'])
    gifts = treasure * prices.TREASURE
    for amount, resource in ((gold, 'gold'), (grain, 'grain')):
        check(0 <= amount <= other[resource])
        check(amount % terms[resource] == 0)
        gifts += amount // terms[resource]
    debits = prices.payment(terms['land'], a['city'], offer, terms['fee'])
    item = None
    if token:
        item = next((i for i in own['items'] if i['token'] == token), None)
        check(item and f"{item['slot']}:{item['item']}" not in realm['owned'])
    if a['city'] in keys:
        # The town price already includes the full treasury. Do not count it twice.
        gifts = (gifts if pooled else 0) - terms['fee'] // GOLD
    gifts += item['points'] if item else 0
    land = terms['land']
    room = sum(row['room'] for row in land.values())
    room += int(direction == 'send' and not a.get('uncommissioned'))
    room -= int(direction == 'receive' and not b.get('uncommissioned'))
    prices.check_overflow(offer, sum(land[k]['count'] + land[k]['room'] for k in keys) - room)
    gifts += sum(land[k]['points'] for k in keys)
    score += gifts
    if not prices.accept(state, gifts, score, offer.get('risk', False) and not recruit):
        return None
    return score, item, affinity, debits


def _gift(state, item, recipient):
    donor = state.officers[item['donor']]
    slot, ident = item['slot'], item['item']
    if item['equipped']:
        equipment._give(state, donor, slot, 0, 'owned')
    equipment._reserve(state, donor.person_id)[slot].remove(ident)
    equipment._store(state, recipient.person_id, slot, ident)
    if (slot, ident) in equipment.UNIQUE:
        state.extension['equipment']['uniques'][f'{slot}:{ident}'].update(
            holder=recipient.person_id, turn=state.turn, method='owned')


def settle(game, state, a, b, offer, result):
    """Run on the campaign's transactional copy, after recording the original union."""
    score, item, affinity, debits = result
    home, other = (state.cities[p['city']] for p in (a, b))
    items = prices.debit(state, debits)
    mode = offer['direction']
    if mode == 'recruit':
        # Personal settlement consumes the allowance. No payment to a former
        # court and no transfers of land, followers or military units.
        key = b['key']
        officer = state.officers[key]
        if b['recruit'] == 'prisoner':
            custody = state.extension['diplomacy']['prisoners'].pop(str(key))
            loyalty = max(20, 80 - custody['loyalty'] // 2)
        else:
            del state.extension['free_locations'][str(key)]
            del state.extension['diplomacy']['displaced'][str(key)]
            loyalty = 60
        if item:
            _gift(state, item, officer)
        home.roster.officer_ids.append(key)
        _appoint(game, state, home, b, a, affinity, score, loyalty)
        return
    other.gold += offer['gold']
    grain_rotation.deposit(state, other, items)
    other.grain += offer['grain']
    if offer.get('treasure'):
        treasures.credit(state, other.id, offer['treasure'])
    if item:
        _gift(state, item, state.officers[state.extension['leaders'][other.owner]])
    diplomacy._change_relation(state, a['owner'], b['owner'], 5)
    if mode != 'alliance':
        _transfer(game, state, a, b, mode, affinity, score)
    keys = offer.get('cities', [offer['city']] if offer.get('city') else [])
    if keys:
        kept = prices.remaining((c.id for c in state.cities.values() if c.owner == home.owner), keys, home.id)
        prices.cede(game, state, keys, kept, other.owner, offer, [a['key'], b['key']])
        game._prune_marches(state)
        game._reconcile_factions(state)
    if mode == 'alliance':
        diplomacy.reconcile_treaty(state, a['owner'], b['owner'], duration=PACT_TURNS)
        until = diplomacy.expiry(state, a['owner'], b['owner'])
        game._note(state, f'聯姻結盟 · {a["name"]} · {b["name"]} · {score:+d} · 同盟 {until - state.turn} 旬')


def _transfer(game, state, a, b, mode, affinity, score):
    home, other = (state.cities[p['city']] for p in (a, b))
    source, destination, person = (other, home, b) if mode == 'receive' else (home, other, a)
    key = person['key']
    officer = state.officers[key]
    if person.get('uncommissioned'):
        state.extension[women_debut.FIELD][str(key)] = dict(city=destination.id, owner=destination.owner)
        game._note(state, f'聯姻 · {person["name"]} · {score:+d} · 隨家遷居，滿十五歲方可入仕')
        return
    transfer_officers(source.roster, destination.roster, [key])
    source.reserves += officer.troops
    officer.troops = 0
    _appoint(game, state, destination, person, a if mode == 'receive' else b,
             affinity, score, officer.loyalty)


def _appoint(game, state, destination, person, spouse, affinity, score, loyalty):
    key = person['key']
    officer = state.officers[key]
    officer.faction_id = destination.owner
    # Preserve the risk of an unhappy recruit. Wedding gifts go to the court,
    # not to the recruit, and never buy personal loyalty.
    leader = state.extension['leaders'][destination.owner]
    trust = officer_bonds.score(state, key, leader) if leader != spouse['key'] else affinity
    officer.loyalty = max(10, min(90, loyalty, 55 + (affinity - 50) // 2 + (trust - 50) // 2))
    officer_relations.apply(game, state, key)
    state.extension['officer_actions'][str(key)] = state.turn
    warning = ' · 忠誠低，宜及時賞賜' if officer.loyalty <= 35 and destination.owner == state.player else ''
    game._note(state, f'聯姻 · {person["name"]} · {score:+d} · 忠誠 {officer.loyalty}{warning}')
