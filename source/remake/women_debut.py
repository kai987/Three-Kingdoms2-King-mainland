"""Historical women enter the family register at 13, outside the service roster."""
from dataclasses import replace

from . import officer_relations, scholarship
from .officers import appearance_values, initialize_officer

FIELD = 'women_debut'
DEBUT = 13
SERVICE = 15


def index(catalog):
    from .households import WOMEN
    catalog.women = {key: catalog.definitions[pid] for pid, key in catalog.ids.items()
                     if pid in WOMEN and catalog.definitions[pid].birth_year is not None}
    catalog.women_posts = {catalog.ids[r['person_id']]: (r['city'], serving)
                           for serving, rows in ((False, catalog.data.get('initial_free_officers', ())),
                                                 (True, catalog.data['initial_officers']))
                           for r in rows if r['person_id'] in WOMEN}


def opening_free_count(catalog):
    year = catalog.data['start_year']
    count = len(catalog.data.get('initial_free_officers', ()))
    for i, person in catalog.women.items():
        if i in catalog.women_posts:
            if not catalog.women_posts[i][1] and early(catalog, i, year):
                count -= 1
        elif person.birth_year + SERVICE <= year < person.service_year:
            count += 1
    return count


def early(catalog, ident, year):
    p = catalog.women.get(ident)
    return p is not None and year < p.birth_year + SERVICE


def residence(state, row, homes):
    city = state.cities[row['city']]
    return homes.get(row['owner'], city) if row['owner'] and city.owner != row['owner'] else city


def _placement(catalog, state, ident, person, parents):
    # An authored opening post takes precedence over speculative family placement.
    if ident in catalog.women_posts:
        key, serving = catalog.women_posts[ident]
        return key, catalog.data['initial_owners'][key] if serving else None
    pid = person.person_id
    for owner, home in parents.get(pid, ()) if state.year < person.birth_year + SERVICE else ():
        if home:
            return home, owner
    plan = next(iter(catalog.data.get('appearance_windows', {}).get(pid, ())), {})
    return plan.get('city') or catalog.data['appearance_locations'].get(pid), plan.get('faction')


def advance(game, state, parents, placements=None):
    """Opening and month start. Recheck capacity for outstanding posts each month."""
    waiting = state.extension[FIELD]
    catalog = game.catalog
    seats = None
    for ident, person in catalog.women.items():
        age = state.year - person.birth_year
        key = str(ident)
        officer = state.officers.get(ident)
        if officer is None:
            # Normal adult entries remain under the authored placement rules.
            if age < DEBUT or (age >= SERVICE and state.year >= person.service_year):
                continue
            place = placements and placements.get(person.person_id)
            city, owner = place or _placement(catalog, state, ident, person, parents)
            if city not in state.cities or catalog.profiles[ident].missing:
                continue
            officer = state.officers[ident] = initialize_officer(
                replace(person, service_year=person.birth_year + DEBUT), ident,
                scholarship.base(catalog, state, ident), year=state.year, rules=catalog.rules,
                **appearance_values(catalog.profiles[ident], catalog.by_id[ident].get('initialization')))
            waiting[key] = dict(city=city, owner=owner if owner != 'neutral' else None)
        row = waiting.get(key)
        if not row:
            continue
        if not officer.alive:
            del waiting[key]
            continue
        if age < SERVICE:
            continue
        owner = row['owner']
        if owner and owner not in state.extension['ended_factions']:
            if seats is None:
                seats = {}
                for city in sorted(state.cities.values(), key=lambda c: c.id):
                    if game._city_occupancy(state, city) < catalog.rules.city_officer_capacity:
                        seats.setdefault(city.owner, {})[city.id] = city
            available = seats.get(owner, {})
            home = available.get(row['city']) or next(iter(available.values()), None)
            if home is None:
                continue
            home.roster.officer_ids.append(ident)
            officer.faction_id = owner
            officer.loyalty = officer_relations.opening_values(
                catalog, ident, faction_id=owner, is_ruler=False)['loyalty']
            officer_relations.apply(game, state, ident)
            if game._city_occupancy(state, home) >= catalog.rules.city_officer_capacity:
                del available[home.id]
            game._note(state, f'{person.name}在{catalog.map_cities[home.id]["name"]}入仕。')
        else:
            state.extension['free_locations'][key] = row['city']
            game._note(state, f'{person.name}在{catalog.map_cities[row["city"]]["name"]}待訪。')
        del waiting[key]


def validate(game, state):
    waiting = state.extension[FIELD]
    if type(waiting) is not dict:
        raise ValueError('Invalid debut register')
    for key, row in waiting.items():
        ident = int(key)
        officer = state.officers.get(ident)
        if (key != str(ident) or ident not in game.catalog.women or not officer or not officer.alive
                or type(row) is not dict or set(row) != {'city', 'owner'} or row['city'] not in state.cities
                or (row['owner'] is not None and row['owner'] not in game.catalog.factions)
                or state.year < min(game.catalog.women[ident].birth_year + DEBUT, game.catalog.women[ident].service_year)
                or officer.faction_id is not None or officer.troops or officer.loyalty
                or key in state.extension['free_locations']
                or key in state.extension.get('diplomacy', {}).get('prisoners', {})):
            raise ValueError('Invalid uncommissioned officer')


def upgrade(game, state):
    """Migrate validated saves only between operations, never pull troops out of a battle."""
    if FIELD in state.extension or state.phase != 'city' or state.extension['pending_succession']:
        return
    from . import agriculture, domestic, equipment, facilities, payroll, treasures

    catalog = game.catalog
    minors = {i for i, p in catalog.women.items() if state.year - p.birth_year < SERVICE
              and i in state.officers and state.officers[i].alive}
    if (minors.intersection(state.extension['leaders'].values()) or minors.intersection(game._march_ids(state))
                or any(str(i) in state.extension.get('diplomacy', {}).get('prisoners', {}) for i in minors)):
        return
    waiting = state.extension[FIELD] = {}
    if minors:
        for city in state.cities.values():
            for i in minors.intersection(city.roster.officer_ids):
                officer = state.officers[i]
                waiting[str(i)] = dict(city=city.id, owner=city.owner if city.owner != 'neutral' else None)
                city.roster.officer_ids.remove(i)
                city.reserves += officer.troops
                officer.troops = officer.loyalty = 0
                officer.faction_id = None
        for i in minors:
            key = str(i)
            city = state.extension['free_locations'].pop(key, None)
            if city:
                waiting[key] = dict(city=city, owner=None)
        from . import diplomacy
        diplomacy.synchronize(game, state)
        payroll.prune(game, state)
        domestic.synchronize(game, state)
        treasures.synchronize(game, state)
        agriculture.vacate_departures(game, state)
        facilities.synchronize(game, state)
    advance(game, state, game._ruler_child_appearance_cities(state))
    equipment.synchronize(game, state)
