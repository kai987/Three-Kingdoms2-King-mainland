"""Resolve starting reserves and historically calibrated active garrisons."""
from collections import defaultdict

from . import capital_openings
from .historical_fronts import FRONTS
from .officers import OFFICER_TROOP_CAP
from .route_hazards import allocate_survivors
from .route_network import available, effective
from .san14_opening_forces import OPENING_TROOPS


# Additional percentage points for the named powers at documented mobilizations.
# The figures are game-scale weights. Historical field armies and surrender
# registers describe different parts of a faction's available strength.
_CAMPAIGN_STRENGTH_BONUS = {
    'mainland184-02': {'yellow_turban': 35},  # Hou Han Shu 71, Huangfu Song
    'mainland200-01': {'yuan_shao': 100, 'liu_biao': 8},  # Sanguozhi 6
    'mainland207-09': {'liu_biao': 8},  # Sanguozhi 6
    'mainland208-10': {'wei': 12, 'wu': 10},  # Sanguozhi 54, Red Cliffs
    'mainland211-07-tongguan': {'ma_teng': 25, 'han_sui': 25},  # Sanguozhi 36, Tong Pass
    'mainland212-12': {'liu_zhang': 12},  # Sanguozhi 31, Yi Province
    'mainland215-08': {'wu': 14},  # Sanguozhi 17, Hefei
    'mainland221-07': {'shu': 8, 'wu': 12},  # Sanguozhi 32 and 58, Yiling
    'mainland234-02': {'shu': 16},  # Jin Shu 1, Wuzhang Plains
    'mainland238-01': {'wei': 10, 'gongsun': 18},  # Jin Shu 1, Liaodong
    'mainland263-05': {'wei': 24, 'shu': 18},  # Sanguozhi 28 and 33
}


def frontier_cities(data):
    active = set(data['active_cities'])
    owners = data['initial_owners']
    # The seasonal camp is not a new mainland mobilization front.
    if data.get('steppe_posts'):
        owners = {k:'neutral' if v=='south_xiongnu' else v for k,v in owners.items()}
    year, month = data['start_year'], data['start_month']
    frontier = set()
    for route in effective(data.get('travel_routes', ()), active, year, month):
        a, b = route['from'], route['to']
        if (a in active and b in active and owners[a] != owners[b]
                and 'neutral' not in (owners[a], owners[b])
                and available(route, year, month)):
            frontier.update((a, b))
    return frontier


def authored(catalog):
    data = catalog.data
    resources = {city: dict(data.get('initial_city_resources', {}).get(
        city, data['initial_resources'])) for city in data['active_cities']}
    troops = {row['person_id']: row['troops'] for row in data['initial_officers']}
    return resources, troops


def _uses_dated_economy(data):
    return (data['id'].startswith('mainland')
            and (data.get('main_scenario') or {}).get('city_economy') == 'dated-scenario-economy-v1')


def mobilize_reserves(catalog, *, frontier=None):
    """Transfer a share of existing city reserves to its opening officers."""
    data = catalog.data
    resources, troops = authored(catalog)
    if not _uses_dated_economy(data):
        return resources, troops

    if frontier is None:
        frontier = frontier_cities(data)
    garrisons = defaultdict(list)
    for row in data['initial_officers']:
        if row.get('court_only') or row['person_id'] in data.get('steppe_posts', ()):
            continue
        garrisons[row['city']].append(row['person_id'])

    def command_score(pid):
        profile = catalog.profiles[catalog.ids[pid]]
        # Mobilization is part of the scenario's original troop allocation.
        # A balance edit must not redistribute it or change reserve rounding.
        martial, intellect = profile.martial_strength, profile.intellect
        if 'martial_strength' in profile.reviewed:
            martial = profile.source_stats['martial_strength']
        if 'intellect' in profile.reviewed:
            intellect = profile.source_stats['intellect']
        return max(martial, intellect * 9 // 10)

    for city, roster in garrisons.items():
        if data.get('full_world') and catalog.map_cities[city].get('world_site'):
            continue  # World garrisons already include the opening mobilization.
        is_front = city in frontier
        military_center = data.get('city_profiles', {}).get(city, {}).get('economy_production') == 'military'
        budget_percent = (60 if military_center else 55) if is_front else 25
        budget = resources[city]['reserves'] * budget_percent // 100
        remaining = budget
        scores = {pid: command_score(pid) for pid in roster}
        ranked = sorted(roster, key=lambda pid: (-scores[pid], catalog.ids[pid]))

        def assign(pid, amount):
            nonlocal remaining
            amount = min(amount, remaining, max(0, OFFICER_TROOP_CAP - troops[pid]))
            troops[pid] += amount
            remaining -= amount

        # A frontline formation gives its main field commanders the larger
        # contingents. Other officers still share the city's mobilization.
        if is_front:
            for pid, share in zip(ranked, (45, 20)):
                if scores[pid] >= 75:
                    assign(pid, budget * share // 100)
        weights = {pid: max(10, scores[pid] - 35) for pid in ranked}
        weight_total = sum(weights.values())
        shared = remaining
        for pid in ranked:
            assign(pid, shared * weights[pid] // weight_total)
        resources[city]['reserves'] -= budget - remaining
    if data.get('diannong_seats'):
        from .diannong import split_stocks
        split_stocks(resources)
    return resources, troops


def _distribute_troops(garrison, target):
    total = sum(garrison)
    if target < total:
        return allocate_survivors(garrison, target, total)

    revised = garrison.copy()
    remaining = target - total
    while remaining:
        available = [i for i, count in enumerate(revised) if count < OFFICER_TROOP_CAP]
        weights = [garrison[i] for i in available]
        # Officers who were already leading troops take reinforcements first.
        if not any(weights):
            weights = [1] * len(available)
        weight_total = sum(weights)
        scale = (remaining + weight_total - 1) // weight_total
        shares = allocate_survivors([weight * scale for weight in weights],
                                    remaining, weight_total * scale)
        for i, share in zip(available, shares):
            added = min(share, OFFICER_TROOP_CAP - revised[i])
            revised[i] += added
            remaining -= added
    return revised


def _deploy_fronts(troops, roster, posts, targets, sources):
    """Move only existing troops, or leave the whole faction as it was."""
    by_city = defaultdict(list)
    donors = []
    source_set = set(sources)
    for person in roster:
        city = posts[person]
        by_city[city].append(person)
        if city in source_set:
            donors.append(person)

    # A variant catalog may have different owners, posts or officer counts.
    # Never try to fill a missing garrison or draw on an unrelated city.
    if source_set.intersection(targets) or not source_set.issubset(by_city):
        return
    needed = 0
    for city, target in targets.items():
        group = by_city.get(city, ())
        current = sum(troops[p] for p in group)
        if not current <= target <= len(group) * OFFICER_TROOP_CAP:
            return
        needed += target - current

    # Reserve at least a third of every donor's strength. The stable runtime
    # id order of the faction roster also breaks ties for indivisible troops.
    spare = [troops[p] * 2 // 3 for p in donors]
    available = sum(spare)
    if not 0 < needed <= available:
        return
    for person, sent in zip(donors, allocate_survivors(spare, needed, available)):
        troops[person] -= sent
    for city, target in targets.items():
        group = by_city[city]
        troops.update(zip(group, _distribute_troops([troops[p] for p in group], target)))


def _apply_reference_totals(catalog, troops):
    data = catalog.data
    if (not (data.get('main_scenario') or {}).get('roster_complete')
            or data.get('officer_count', 0) < 1083):
        return
    targets = OPENING_TROOPS.get(data['id'])
    if targets is None:
        return

    scenario = data['main_scenario']
    fronts = {} if scenario.get('fictional') or scenario.get('group') == 'if' else FRONTS.get(data['id'], {})
    rosters = defaultdict(list)
    posts = {}
    for row in data['initial_officers']:
        person, city = row['person_id'], row['city']
        # Mainland totals exclude pre-mobilized frontier troops even when
        # the opening assigns their command to the Han, Wei or Jin court.
        if row.get('court_only') or person in data.get('steppe_posts', ()) or (data.get('full_world') and catalog.map_cities[city].get('world_site')):
            continue
        rosters[data['initial_owners'][city]].append(person)
        posts[person] = city
    for faction, target in targets.items():
        roster = sorted(rosters[faction], key=catalog.ids.__getitem__)
        # Keep reserves and per-officer limits independent of the reference game.
        target = min(target, len(roster) * OFFICER_TROOP_CAP)
        garrison = [troops[person] for person in roster]
        troops.update(zip(roster, _distribute_troops(garrison, target)))
        if faction in fronts:
            _deploy_fronts(troops, roster, posts, *fronts[faction])


def resolve(catalog):
    """Return effective opening stocks and officer strengths without drawing RNG."""
    data = catalog.data
    if not _uses_dated_economy(data):
        return authored(catalog)

    frontier = frontier_cities(data)
    resources, troops = mobilize_reserves(catalog, frontier=frontier)
    bonus = _CAMPAIGN_STRENGTH_BONUS.get(data['id'], {})
    for row in data['initial_officers']:
        city, person = row['city'], row['person_id']
        owner = data['initial_owners'][city]
        if owner == 'neutral' or person in data.get('steppe_posts', ()) or (data.get('full_world') and catalog.map_cities[city].get('world_site')):
            continue
        increase = (20 if city in frontier else 12) + bonus.get(owner, 0)
        troops[person] = min(OFFICER_TROOP_CAP, troops[person] * (100 + increase) // 100)
    for city in ('henan', 'jingzhao'):
        if city not in resources or not (capital := capital_openings.opening(data, city)):
            continue
        resources[city].update({field: capital[field] for field in resources[city].keys() & capital.keys()})
        roster = [row['person_id'] for row in data['initial_officers'] if row['city'] == city and not row.get('court_only')]
        garrison = [troops[person] for person in roster]
        total = sum(garrison)
        target = total * capital['troop_percent'] // 100
        if target < total:
            revised = allocate_survivors(garrison, target, total)
        elif target > total:
            room = [OFFICER_TROOP_CAP - count for count in garrison]
            capacity = sum(room)
            if capacity == 0:
                continue
            additions = allocate_survivors(room, min(target - total, capacity), capacity)
            revised = [count + extra for count, extra in zip(garrison, additions)]
        else:
            continue
        troops.update(zip(roster, revised))
    _apply_reference_totals(catalog, troops)
    return resources, troops
