"""One live quote per family view or order. No save-side prices or random rolls."""
from collections import defaultdict

from . import (battle_command, diplomacy, equipment, grain_units, officer_bonds, officer_relations,
               public_granary, succession, transport_capacity, women_debut)
from .errors import GameError
from .officers import deserialize_officer_ref, transfer_officers
from .strategy import check

GOLD = 20
GRAIN = 100
RESISTANCE = 55
PACT_COST = 12
PACT_TURNS = 36
# Named signature officers get the same premium as other exceptional officers.
SIGNATURES = frozenset(f'san14-candidate-{n:04}' for n in (987, 565, 769, 557))


def value(officer):
    p = officer.profile
    stats = (battle_command.rating(officer), p.martial_strength, p.intellect, p.politics or 50, p.virtue)
    premium = 25 if max(stats) >= 95 or officer.person_id in SIGNATURES else 0
    return 5 + sum(stats) // 25 + premium


def dynasties(game, state, owners, locations):
    """The ruler's recorded blood family, current adoptive ties and named heir."""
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
    policy = officer_relations.policy()
    for row in (*policy['records'], *policy['exceptions']):
        if row['kind'] == 'adopted' and row.get('start_year', 1) <= state.year <= row.get('end_year', 400):
            adopted[row['ruler_id']].add(row['person_id'])
    index = succession.family_index(state)
    result = set()
    for owner, ids in rosters.items():
        leader = leaders.get(owner)
        if leader not in state.officers:
            continue
        result.add(leader)
        result.update(succession.family_priorities(state, leader, ids, index=index))
        children = adopted[state.officers[leader].person_id]
        result.update(i for i in ids if state.officers[i].person_id in children)
        for key, date in succession.historical_order(game, state, owner, leader):
            if key in ids and (date is None or date <= (state.year, state.month)):
                result.add(key)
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


def quote(game, state, candidates, away, fee):
    """Index transferable stock, seats and realm terms outside the pair loop."""
    player = state.player
    leaders = state.extension['leaders']
    seats = public_granary.headquarters(game, state)
    capital = seats.get(player, game.catalog.factions.get(player, {}).get('city'))
    cap = game.catalog.rules.city_officer_capacity
    cities, realms, land = {}, {}, {}
    busy = set()
    for group in (state.extension['travel']['marches'], state.extension.get('logistics', {}).get('convoys', ())):
        for row in group:
            busy.update((row['source'], row['target']))
    for city in state.cities.values():
        if city.owner != player:
            continue
        ids = city.roster.officer_ids
        if (city.id not in busy and city.id != capital and leaders[player] not in ids
                and not away.intersection(ids)):
            land[city.id] = dict(count=len(ids), points=60 + min(100, city.gold // 100 +
                city.grain // (1000 * grain_units.scale()) + city.reserves // 200))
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
                record.update(can_pay=city.gold >= fee, gold=max(0, city.gold - fee), grain=transport_capacity.current_grain(state, city),
                              items=list(_inventory(game, state, city, away)))
            else:
                record.update(gold=diplomacy.gift_space(game, state, city, 'gold'),
                              grain=public_granary.room(game, state, city, seats))
        if owner != player and owner not in realms:
            rank = diplomacy.effective_relation(state, player, owner)
            allied = diplomacy.allied(state, player, owner)
            pact = not diplomacy._rupture_now(state, diplomacy._pair(player, owner))
            realms[owner] = dict(diplomacy=(rank - 50) // 5 + (5 if allied else 0),
                                alliance=PACT_COST if pact else None, owned=_owned(state, leaders[owner]))
    return dict(gold=GOLD, grain=GRAIN * grain_units.scale(), resistance=RESISTANCE, duration=PACT_TURNS,
                cities=cities, realms=realms, land=land)


def negotiate(state, a, b, terms, offer):
    check(a.get('dynasty') and (b.get('dynasty') or b.get('recruit')) and type(offer) is dict
          and set(offer) == {'direction', 'gold', 'grain', 'equipment', 'city'})
    direction, gold, grain = offer['direction'], offer['gold'], offer['grain']
    key, token = offer['city'], offer['equipment']
    check(type(gold) is int and type(grain) is int and type(key) is str and type(token) is str)
    recruit = direction == 'recruit'
    check(recruit == bool(b.get('recruit')))
    own = terms['cities'][a['city']]
    other = own if recruit else terms['cities'][b['city']]
    realm = dict(diplomacy=0, owned=b['owned']) if recruit else terms['realms'][b['owner']]
    affinity = officer_bonds.score(state, a['key'], b['key'])
    score = affinity - terms['resistance'] + realm['diplomacy']
    if recruit:
        check(not key and own['room'] > 0)
        score -= b['worth']
    elif direction == 'alliance':
        check(realm['alliance'] is not None)
        score -= realm['alliance']
    elif direction == 'receive':
        check(not b['ruler'] and (b.get('uncommissioned') or own['room'] > 0))
        score -= b['worth']
    else:
        check(direction == 'send' and not a['ruler'] and (a.get('uncommissioned') or other['room'] > 0))
        score += a['worth']
    for amount, resource in ((gold, 'gold'), (grain, 'grain')):
        check(0 <= amount <= min(own[resource], other[resource]))
        check(amount % terms[resource] == 0)
        score += amount // terms[resource]
    item = None
    if token:
        item = next((i for i in own['items'] if i['token'] == token), None)
        check(item and f"{item['slot']}:{item['item']}" not in realm['owned'])
        score += item['points']
    if key:
        city = terms['land'].get(key)
        room = own['room'] + int(direction == 'send' and not a.get('uncommissioned'))
        room -= int(direction == 'receive' and not b.get('uncommissioned'))
        check(city and key != a['city'] and city['count'] <= room)
        score += city['points']
    if score <= 0:
        raise GameError(f'聯姻評分 {score}，還差 {1-score} 分。')
    return score, item, affinity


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
    score, item, affinity = result
    home, other = (state.cities[p['city']] for p in (a, b))
    home.gold -= offer['gold']
    home.grain -= offer['grain']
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
    other.grain += offer['grain']
    if item:
        _gift(state, item, state.officers[state.extension['leaders'][other.owner]])
    diplomacy._change_relation(state, a['owner'], b['owner'], 5)
    if mode != 'alliance':
        _transfer(game, state, a, b, mode, affinity, score)
    if offer['city']:
        territory = state.cities[offer['city']]
        transfer_officers(territory.roster, home.roster, list(territory.roster.officer_ids))
        territory.owner = other.owner
        game._prune_marches(state)
        game._reconcile_factions(state)
    if mode == 'alliance':
        diplomacy.reconcile_treaty(state, home.owner, other.owner, duration=PACT_TURNS)
        until = diplomacy.expiry(state, home.owner, other.owner)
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
