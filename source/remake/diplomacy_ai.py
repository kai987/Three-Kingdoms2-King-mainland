"""Read-only strategy for the same diplomacy orders available to players."""
from collections import defaultdict

from . import command_books, diplomacy, diplomacy_envoys, dynamic_diplomacy, grain_relief, grain_units, historical_campaigns, succession
from .officers import ref_sort_key

TREATY_TURNS = 12
REPEAT_TURNS = 3
SURRENDER_GRACE_TURNS = 3
SURRENDER_MAX_CITIES = 3
GIFT_RESERVE = {'gold': 500, 'grain': 2000}


def _envoy_key(state, city, envoy):
    officer = state.officers[envoy['id']]
    return (-(envoy['intellect'] + envoy['virtue'] + 2 * envoy.get('politics', 0)), officer.troops, city, ref_sort_key(envoy['id']))


def _recent_orders(state, owner):
    # One read per proposal batch. Rebuild after any intervening action.
    return {(row['factions'][1], row['details']['action'])
            for row in state.extension['events']['items']
            if row['kind'] == 'diplomacy_result' and row['turn'] > state.turn - REPEAT_TURNS
            and row['factions'][0] == owner}


def _frontiers(ai):
    holdings, borders = defaultdict(list), defaultdict(set)
    game, state = ai.game, ai.state
    # Resolve dated physical links once for this proposal. A preceding order
    # can have transferred cities, so never cache their owners or borders.
    phase = getattr(game, '_ai_routes', None)
    graph = game._directional_neighbors(game._known_routes(state),
                                        phase[1] if phase and phase[0] is game.catalog.data else {})
    for city in state.cities.values():
        if city.owner == 'neutral':
            continue
        holdings[city.owner].append(city)
        borders[city.owner].update(key for key in graph.get(city.id, ()) if key in state.cities
                                  and state.cities[key].owner not in (city.owner, 'neutral'))
    return holdings, borders


def _gift(state, cities, target_cities, current, desired, *, game=None, multiplier=1, resources=GIFT_RESERVE):
    """Give only surplus and stop at the smallest amount that meets the goal."""
    if not cities:
        return None
    room = {key: max(diplomacy.gift_space(game, state, other, key) for other in target_cities)
            for key in resources}
    choices = []
    for city in cities:
        source = state.cities[city['id']]
        envoy = min(city['envoys'], key=lambda row: _envoy_key(state, source.id, row))
        for resource in resources:
            reserve = GIFT_RESERVE[resource]
            if resource == 'grain':
                reserve = grain_units.amount(reserve)
            stock = getattr(source, resource)
            maximum = min(stock // 2, stock - reserve, city['limits'][resource], room[resource])
            minimum = diplomacy.gift_minimum(resource, multiplier, current, state)
            if maximum < minimum:
                continue
            gain = lambda amount: diplomacy.gift_gain(resource, amount, envoy['intellect'], envoy['virtue'],
                state=state, multiplier=multiplier, hostile=current == 0, politics=envoy.get('politics', 0))
            _, unit = diplomacy.gift_limits(resource, state=state)
            unit *= multiplier
            achieved = min(desired, current + gain(maximum))
            if achieved <= current:
                continue
            thresholds = (minimum, *range(2 * unit, maximum, unit))
            amount = next((size for size in thresholds if current + gain(size) >= achieved), maximum)
            # Equivalent units, then the lower fraction of the donor's stock.
            choices.append((-achieved, amount * 1000 // unit, amount * 1000 // stock,
                            _envoy_key(state, source.id, envoy), resource, amount, source.id, envoy['id']))
    if choices:
        _, _, _, _, resource, amount, city, envoy = min(choices)
        return dict(city=city, envoy=envoy, resource=resource, amount=amount)
    return None


def _request_target(ai, target, enemy_owners, marches, ally_cities, historical_targets):
    """Ask for an attack the ally can supply against one of our border rivals."""
    state = ai.state
    if (target['id'] == state.player or not ai.budget
            or not command_books.can_spend(state, target['id'], 'depart')):
        return None
    eligible = [state.cities[key] for key in target['attack_cities']
                if state.cities[key].owner in enemy_owners and (target['id'], key) not in marches
                and (not historical_targets or key in historical_targets)]
    if not eligible or ai.grain_outlook(target['id'])[0] is not None:
        return None
    ranked = sorted(((ai.attack_requirement(city), city.id, city) for city in eligible),
                    key=lambda row: row[:2])
    # Inspect the three easiest fronts. Route quotes are expensive in large campaigns.
    for required, key, city in ranked[:3]:
        for source in ally_cities:
            if not any(neighbor.id == key for neighbor in ai.neighbors(source)):
                continue
            option = ai.attack_option(source, city)
            if option and option['survivors'] >= required:
                return key
    return None


def _truce_source(state, donors):
    # An envoy's stats do not change a truce. Pay from the largest safe balance
    # and leave the most heavily armed officers available for defence.
    minimum = GIFT_RESERVE['gold'] + dynamic_diplomacy.COMPENSATION
    payer = min((row for row in donors if state.cities[row['id']].gold >= minimum),
                key=lambda row: (-state.cities[row['id']].gold, row['id']), default=None)
    if payer is None:
        return None
    envoy = min(payer['envoys'], key=lambda e: (state.officers[e['id']].troops, ref_sort_key(e['id'])))
    return dict(city=payer['id'], envoy=envoy['id'])


class Council:
    """Read-only facts shared between proposals until an order changes the board."""
    def __init__(self, ai):
        state = ai.state
        self.conflicts = diplomacy.active_conflicts(state)
        # Goodwill is logged only on arrival. Count outbound gifts as pending
        # even across a save or a diversion to a new capital.
        self.pending_gifts = {(row['owner'], row['target'])
                              for row in diplomacy_envoys._missions(state).values()}
        self.holdings, borders = _frontiers(ai)
        self.sorted_cities = {side: sorted(cities, key=lambda c: c.id)
                              for side, cities in self.holdings.items()}
        self.powers = {side: diplomacy.faction_power(state, cities)
                       for side, cities in self.holdings.items()}
        self.border_owners = {side: {state.cities[k].owner for k in keys}
                              for side, keys in borders.items()}
        # Beyond borders the planner can only recover captives or ask an ally
        # to attack. Rebuild with the council after every accepted order.
        self.candidates = defaultdict(set)
        for owner, neighbors in self.border_owners.items():
            self.candidates[owner].update(neighbors)
        for a, b in historical_campaigns.alliances(state):
            self.candidates[a].add(b)
            self.candidates[b].add(a)
        for captive in diplomacy._section(state, 'prisoners').values():
            self.candidates[captive['origin']].add(captive['captor'])
        self.fronts = historical_campaigns.priority_fronts(state, borders)
        self.opponents = {side: {state.cities[k].owner for k in keys}
                          for side, keys in self.fronts.items()}


def orders(ai, owner, *, council=None):
    """Return deterministic proposals. Only the shared service can commit them."""
    game, state = ai.game, ai.state
    books = state.extension['command_books']['factions'].get(owner)
    if (not books or owner == state.player or not command_books.can_spend(state, owner, 'diplomacy')
            or any(row['kind'] == 'diplomacy' for row in books['orders'])):
        return []
    council = council or Council(ai)
    active, hostile_pairs = council.conflicts
    options = diplomacy.command_options(game, state, owner, hostile=hostile_pairs, council=council,
                                        candidates=council.candidates[owner])
    if not options['can_command']:
        return []
    cities = options['cities']
    city, envoy = min(((city['id'], envoy) for city in cities for envoy in city['envoys']),
                      key=lambda pair: _envoy_key(state, *pair))
    base = dict(city=city, envoy=envoy['id'])

    holdings, border_owners = council.holdings, council.border_owners
    historical_fronts, historical_opponents = council.fronts, council.opponents
    powers = council.powers
    own_borders = border_owners.get(owner, set())
    discretionary = command_books.remaining(state, owner) > command_books.cost('diplomacy')
    # Reject rows that cannot yield an order in either food state before
    # projecting a whole realm. Keep the original ordering and pricing pool.
    recent = _recent_orders(state, owner)
    candidates = []
    for option in options['targets']:
        target, actions = option['id'], option['actions']
        neighbor = target in own_borders
        protected = (target in historical_opponents.get(owner, set())
                     or owner in historical_opponents.get(target, set()))
        gift = (actions['goodwill'] and discretionary and (target, 'goodwill') not in recent
                and (owner, target) not in council.pending_gifts)
        request = discretionary and actions['request_attack'] and (target, 'request_attack') not in recent
        surrender = (actions['surrender'] and state.turn > SURRENDER_GRACE_TURNS
                     and len(holdings[target]) <= SURRENDER_MAX_CITIES)
        peaceful = (owner, target) not in hostile_pairs and (target, owner) not in hostile_pairs
        treaty = discretionary and ((target != state.player and
                  (actions.get('commerce') or actions.get('truce') and powers[target] > powers[owner]))
                  or peaceful and (actions['alliance'] or gift))
        if actions['return_captives'] or request or (neighbor and not protected and (surrender or treaty)):
            candidates.append((option, protected, gift, request, surrender, peaceful))
    if not candidates:
        return []

    proposals = []
    runway, shortages = ai.grain_outlook(owner)
    recovering = runway is not None
    food_priority = grain_relief.imminent_shortages(shortages)
    donors = [city for city in cities if city['id'] not in food_priority]

    payer = _truce_source(state, donors) if recovering and discretionary and diplomacy.modern(state) else None

    def add(rank, target, action, **fields):
        threat = powers[target] if action == 'truce' else 0
        proposals.append(((rank, -threat, target), dict(base, action=action, target=target) | fields))

    friendly = diplomacy.friendly(state)
    strengths = (diplomacy.military_strengths(state)
                 if diplomacy.modern(state) and any(row['score'] == 0 for row in options['targets']) else {})
    for option, protected_front, can_gift, request, surrender, peaceful in candidates:
        target, actions, score = option['id'], option['actions'], option['score']
        if target not in own_borders and recovering:
            continue
        multiplier = diplomacy.gift_factor(state, owner, target, score, strengths=strengths)
        if (discretionary and not recovering and actions.get('commerce') and target != state.player
                and not protected_front and target in own_borders):
            add(3, target, 'commerce')
        if recovering:
            if (payer and actions.get('truce') and target != state.player
                    and not protected_front and powers[target] > powers[owner]
                    and dynamic_diplomacy.truce_receiver(holdings[target]) is not None):
                add(1, target, 'truce', **payer)
                continue
            if (discretionary and target in own_borders and not option['alliance']
                    and not protected_front and peaceful):
                if actions['alliance']:
                    add(0, target, 'alliance', duration=TREATY_TURNS)
                elif can_gift and score < diplomacy.NORMAL:
                    gift = _gift(state, donors, holdings[target], score, diplomacy.NORMAL, game=game, multiplier=multiplier,
                                 resources=('gold',))
                    if gift:
                        add(2, target, 'goodwill', **gift)
            continue
        if actions['return_captives']:
            captives = (state.officers[row['id']] for row in option['captives'])
            captive = min(captives, key=lambda row: (
                -(row.profile.martial_strength + row.profile.intellect + row.profile.virtue),
                ref_sort_key(row.runtime_id)))
            if diplomacy.can_recover(score, envoy['intellect'], envoy['virtue'], state=state):
                add(0, target, 'return_captives', prisoner=captive.runtime_id)
            elif can_gift:
                desired = next(value for value in range(score + 1, diplomacy.maximum(state) + 1)
                               if diplomacy.can_recover(value, envoy['intellect'], envoy['virtue'], state=state))
                gift = _gift(state, donors, holdings[target], score, desired, game=game, multiplier=multiplier)
                if gift:
                    add(3, target, 'goodwill', **gift)
                # Do not propose a second gift for the same pair.
                can_gift = False
        if (surrender and target in own_borders and not protected_front
                and not succession.refuses_diplomatic_surrender(state, target)):
            lost_city = any(key in state.cities and initial == target and state.cities[key].owner != target
                            for key, initial in game.catalog.data['initial_owners'].items())
            if lost_city or score < diplomacy.NORMAL:
                add(1, target, 'surrender')
        if not discretionary:
            continue
        if request:
            attack_city = _request_target(ai, option, own_borders, active, holdings[target],
                                          historical_fronts.get(target, set()))
            if attack_city:
                add(2, target, 'request_attack', attack_city=attack_city)
        if protected_front or target not in own_borders or not peaceful:
            continue
        common_rivals = {rival for rival in own_borders & border_owners.get(target, set())
                         if powers[rival] >= max(powers[owner], powers[target])
                         and not historical_campaigns.allied(state, owner, rival)
                         and not historical_campaigns.allied(state, target, rival)}
        if not common_rivals:
            continue
        # A treaty needs a third enemy. Two remaining sides cannot renew it.
        if can_gift and score < friendly:
            gift = _gift(state, donors, holdings[target], score, friendly, game=game, multiplier=multiplier)
            if gift:
                add(4, target, 'goodwill', **gift)
        if actions['alliance']:
            add(5, target, 'alliance', duration=TREATY_TURNS)

    return [payload for _, payload in sorted(proposals, key=lambda row: row[0])]
