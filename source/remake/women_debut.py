"""Historical women enter the family register at 13, outside the service roster."""
from dataclasses import replace

from . import marriage_register, officer_relations, scholarship
from .officers import appearance_values, initialize_officer

FIELD = 'women_debut'
DEBUT = 13
SERVICE = 15

# Game estimates only. Keep the transcribed scenarios (and their save hashes)
# intact. The final column gives the residence in newly covered openings.
LIFESPANS = {
    'san14-candidate-0640': (198, 232, 'xiapi'),    # Diaochan
    'san14-candidate-0584': (210, 237, 'lujiang'),  # Da Qiao
    'san14-candidate-0411': (210, 239, 'lujiang'),  # Xiao Qiao
}


def apply_lifespans(data):
    """Extend the calendar and place the Qiao sisters at the Wu court."""
    year = data['start_year']
    court = []
    for person in data['people']:
        pid = person['person_id']
        if pid not in LIFESPANS:
            continue
        old, end, city = LIFESPANS[pid]
        if person['death_year'] != old:
            continue
        person.update(death_year=end, chronology_basis='game_lifespan_estimate',
                      chronology_design=dict(historical_death_year=None, retirement_year=end))
        era = data.get('era_assignments', {}).get(pid)
        if not era:
            continue
        plan = era['appearance_plan']
        if plan['status'] == 'future_free':
            # The family register precedes the imported service window.
            plan['start'] = [person['birth_year'] + DEBUT, 1]
        if plan['end'] == [old, 12]:
            plan['end'] = [end, 12]
        for window in data.get('appearance_windows', {}).get(pid, ()):
            if window['end'] == [old, 12]:
                window['end'] = [end, 12]
        if year == old:
            era.update(year_state='available', death_year_resolved=False)
        if not (old < year <= end and era['year_state'] == 'dead' and city in data['active_cities']):
            continue
        # Opening only. An empty arrival list prevents later spawns in saves
        # that started without this person under the former lifespan.
        data['appearance_locations'][pid] = city
        data['appearance_windows'][pid] = []
        post = dict(person_id=pid, city=city, resolve_death_year=year == end)
        serving = pid in marriage_register.WU_WIDOWS
        if serving:
            if data['initial_owners'][city] != 'wu':
                raise ValueError('The Qiao sisters require a Wu residence')
            court.append(dict(post, court_only=True, troops=0, ruler=False))
        else:
            data['initial_free_officers'].append(post)
            data['coverage']['initial_free'] = len(data['initial_free_officers'])
        basis = 'game_lifespan_estimate'
        status = 'serving' if serving else 'free'
        review = dict(basis=basis, historical_certainty='authorial_region_placement',
                      note=('喪偶後仍居孫吳廬江，居城與退場年為本作推定。' if serving else
                            '退場年與在野地點均為本作推定。'), source_urls=[])
        for group, field in (('bases', 'basis'), ('reference_classes', 'historical_certainty')):
            counts = data['placement_completion'][group]
            previous = era['placement_review'][field]
            counts[previous] -= 1
            if not counts[previous]:
                del counts[previous]
            counts[review[field]] = counts.get(review[field], 0) + 1
        era.pop('exclusion_kind', None)
        era.update(status=status, city=city, faction='wu' if serving else None, reason=None, placement_basis=basis,
                   year_state='death_year_review' if year == end else 'available',
                   death_year_resolved=year == end, posting_reference=None,
                   appearance_plan=dict(start=[year, data['start_month']], end=[end, 12],
                                        city=city, status=status, basis=basis),
                   placement_review=review)
    if court:
        data['initial_officers'].extend(court)
        wu = next(f for f in data['factions'] if f['id'] == 'wu')
        wu['initial_officers'] += len(court)
        coverage = data['coverage']
        for field in ('initial_serving', 'planned_serving'):
            coverage[field] += len(court)
        count = sum(row['city'] == court[0]['city'] for row in data['initial_officers'])
        coverage['planned_max_city_roster'] = max(coverage['planned_max_city_roster'], count)


def migrate_calendar(catalog, state):
    """Move obsolete annual receipts, never revive a person who already died."""
    if state.extension.get('lifespan') == 'none':
        return
    for pid, (old, end, _) in LIFESPANS.items():
        if not catalog.data['start_year'] <= old < state.calendar_cursor:
            continue
        officer = state.officers.get(catalog.ids.get(pid))
        if not officer or officer.alive or catalog.definitions[pid].death_year != end:
            continue
        previous = f'remove_after_death_year:{pid}:{old + 1}'
        if previous in state.year_events:
            state.year_events.remove(previous)
            if state.calendar_cursor > end:
                state.year_events.append(f'remove_after_death_year:{pid}:{end + 1}')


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
