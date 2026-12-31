"""Local civil staff: a separate, deterministic pool outside historical IDs.

Only committed game transactions call synchronization. Views and validation do
not draw randomness, generate people, collect salaries or emit events.
"""
from . import grain_rotation
from copy import deepcopy
from dataclasses import replace
from functools import lru_cache
from hashlib import sha256
import re

from .errors import GameError
from . import family_portraits, clerk_pool
from .local_portrait_data import WEIGHTS, PREVIOUS_WEIGHTS
from . import rim_sites, silk_road, local_staff, command_books, historical_campaigns, payroll, view_transport
from .officers import (OfficerProfile, PersonDefinition, initialize_officer,
                       is_generated_ref, year_state, YearState)


# Keep the v1 random namespaces for historical profiles and replays.
SCHEMA = 'tk2-civil-staff-v1'
PREVIOUS_SCHEMA = 'tk2-civil-staff-v2'
REGIONAL_SCHEMA = 'tk2-civil-staff-v3'
# Membership is fixed for this catalog version. No per-candidate roster scan.
ADMIN_SEATS = frozenset((*rim_sites.SITES, *silk_road.SITES))
RULES = dict(hire_gold=60, monthly_salary=payroll.CLERK_GOLD, monthly_salary_grain=payroll.CLERK_GRAIN,
             candidate_months=3,
             cooldown_months=3, shortage_months=2, ordinary_target=2,
             large_target=3, single_probability=60, large_probability=30,
             guaranteed_after_misses=3, income_bonus_cap_percent=15)
SPECIALTIES = ('commerce', 'farming', 'recruitment')
LEGACY_PORTRAITS = ('clerk-1', 'clerk-2', 'clerk-3')
PORTRAIT_POOLS = {
    'male': tuple(f'clerk-{number:02d}' for number in range(1, 8)),
    'female': tuple(f'clerk-{number:02d}' for number in range(8, 21)),
}
# Preserve the complete numeric event dictionary prefix, including retired identities.
PREVIOUS_POOLS = dict(PORTRAIT_POOLS, female=PORTRAIT_POOLS['female'][:3])
PORTRAITS = (family_portraits.KEYS[:96] + LEGACY_PORTRAITS + PREVIOUS_POOLS['male'] + PREVIOUS_POOLS['female']
             + tuple(f'local-{key}-{i}' for key in local_staff.LEGACY_NAMES for i in range(1,6))
             + family_portraits.KEYS[96:]
             + tuple(f'local-{key}-{i}' for key, pools in PREVIOUS_WEIGHTS.items() for rows in pools
                     for i, _ in rows if i > 5 or key not in local_staff.LEGACY_NAMES)
             + PORTRAIT_POOLS['female'][3:]
             + tuple(f'local-{key}-{i}' for key, pools in WEIGHTS.items() for i, _ in pools[1][6:]))
_ID = re.compile(r'clerk-([0-9]{6,12})\Z')
_CITY_FIELDS = {'owner', 'owner_since_tick', 'shortage_since_month',
                'zero_since_tick', 'last_checked_month', 'misses',
                'cooldown_until_month', 'candidate'}
_RECORD_FIELDS = {'id', 'name', 'portrait', 'specialty', 'profile', 'health',
                  'troops', 'experience', 'offered_month', 'expires_month'}
_EMPLOYEE_FIELDS = _RECORD_FIELDS | {'city', 'owner', 'hired_month', 'paid_month',
                                    'unpaid_months', 'working', 'action_turn'}
_SURNAMES = tuple('王李張劉陳楊黃趙吳周徐孫馬朱胡郭何高林羅鄭梁謝宋唐許韓馮鄧曹彭曾蕭田董袁潘于蔣蔡杜葉程魏蘇呂丁任沈姚盧姜崔鍾譚陸汪范金石廖賈夏韋傅方白孟康秦江尹薛閻段雷侯龍史陶黎賀顧毛郝龔邵萬錢嚴洪武莫孔向湯')
_FIRST = tuple('文子仲公伯元明承景世德思正安永建成士志清廣俊紹興定昌守尚仁')
_LAST = tuple('安平和明成良遠達信義謙寧恭敬賢章方直裕修勤慎誠敏通順泰寬宏忠')


def month_index(state):
    return state.year * 12 + state.month - 1


def _tick(state):
    return month_index(state) * 3 + (state.day - 1) // 10


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _step(value):
    value ^= (value << 13) & 0xffffffff
    value ^= value >> 17
    value ^= (value << 5) & 0xffffffff
    return value & 0xffffffff


def _seed(value):
    return int.from_bytes(sha256(value.encode('utf-8')).digest()[:4], 'little') or 1


def _draw(pool):
    rng = pool['rng']
    rng['state'] = _step(rng['state'])
    rng['draws'] += 1
    return rng['state']


def target(campaign, city_id):
    if city_id in ADMIN_SEATS:
        return 3  # two garrison officers and a local administrator
    tier = campaign.catalog.data.get('city_profiles', {}).get(city_id, {}).get('tier')
    return RULES['large_target'] if tier in {'large', 'giant'} else RULES['ordinary_target']


def _historical_count(state, city):
    return sum(not is_generated_ref(ident) and ident in state.officers and state.officers[ident].alive
               for ident in city.roster.officer_ids)


def city_count(state, city_id):
    pool = state.extension.get('civil_staff', {})
    city = state.cities.get(city_id)
    return sum(is_generated_ref(ident) and ident in state.officers and state.officers[ident].alive
               for ident in city.roster.officer_ids) if city else 0


def city_occupancy(state, city):
    """Capacity counts the actual roster, not projected arrivals."""
    return len(city.roster.officer_ids)


def _incoming_transfers(state):
    by_city = {}
    for march in state.extension.get('travel', {}).get('marches', ()):
        if march.get('kind') == 'transfer' and state.turn <= march.get('arrival_turn', -1) <= state.turn + 3:
            by_city.setdefault(march.get('target'), []).append(march)
    return by_city


def _effective_count(state, city, incoming=None):
    ids = {i for i in city.roster.officer_ids if i in state.officers and state.officers[i].alive}
    # A marching officer remains in the source roster. Only a friendly transfer
    # arriving within three ten-day turns also covers the destination's need.
    marches = (state.extension.get('travel', {}).get('marches', ()) if incoming is None
               else incoming.get(city.id, ()))
    for march in marches:
        if (march.get('kind') == 'transfer' and march.get('target') == city.id
                and march.get('owner') == city.owner
                and state.turn <= march.get('arrival_turn', -1) <= state.turn + 3):
            path = march.get('quote', {}).get('path', [march.get('source'), city.id])
            if (not path or path[0] not in state.cities or state.cities[path[0]].owner != city.owner
                    or any(key not in state.cities or not historical_campaigns.transit_allowed(
                        state, city.owner, state.cities[key].owner) for key in path)):
                continue
            ids.update(i for i in march['officers'] if i in state.officers and state.officers[i].alive)
    # Transport escorts unload and return home; they never fill a permanent
    # administrative post in the receiving city.
    return len(ids)


def _ledger(state, city):
    m, tick = month_index(state), _tick(state)
    count = _historical_count(state, city)
    return dict(owner=city.owner, owner_since_tick=tick,
                shortage_since_month=m, zero_since_tick=tick if count == 0 else None,
                last_checked_month=None, misses=0, cooldown_until_month=0,
                candidate=None)


def empty(campaign, state):
    """A valid save skeleton; no candidates, income, events or random draws."""
    pool = dict(schema=REGIONAL_SCHEMA,
                rng=dict(state=_seed(f'{SCHEMA}:appearance:{state.seed}'), draws=0),
                next_id=1, cities={key: _ledger(state, city) for key, city in state.cities.items()},
                people={}, last_payroll_month=month_index(state))
    for key, city in state.cities.items():
        if _historical_count(state, city) >= target(campaign, key):
            pool['cities'][key]['shortage_since_month'] = None
    return pool


def initialize(campaign, state):
    if 'civil_staff' in state.extension:
        raise ValueError('Civil staff already initialized')
    state.extension['civil_staff'] = empty(campaign, state)
    synchronize(campaign, state, opening=True)


def _immutable_record(campaign, state, number, *, legacy=False, legacy_portrait=False, previous=False):
    """Independent per-ID source; validation can verify generated attributes."""
    names = getattr(campaign.catalog, 'historical_names', None)
    if names is None:
        names = frozenset(row['name'] for row in campaign.catalog.by_id.values())
    expanded = state.extension['civil_staff']['schema'] == REGIONAL_SCHEMA
    record = _identity_template(state.seed, number, frozenset(names), legacy, legacy_portrait, previous, expanded)
    return dict(record, profile=record['profile'].copy())


def _culture(campaign, origin, *, original=False):
    data = campaign.catalog.data
    return local_staff.locale(origin, data.get('steppe_camp'), data.get('silk_court'), original=original)


def _recruit_record(campaign, state, number, origin):
    """Localize modern portraits without altering the archived identity source."""
    person = _immutable_record(campaign, state, number)
    culture = _culture(campaign, origin, original=True) if origin else None
    if culture and 'gender' in person:
        index = _seed(f'{SCHEMA}:local:{state.seed}:{number}:{origin}') % 5
        if origin in rim_sites.SITES:
            index = (_seed(f'{SCHEMA}:rim:{state.seed}:{culture}') + number) % len(local_staff.LEGACY_NAMES[culture])
        # The old five-way draw still determines gender, even in newly split locales.
        gender = 'male' if index < 3 else 'female'
        if state.extension['civil_staff']['schema'] == SCHEMA:
            name = local_staff.LEGACY_NAMES[culture][index]
            portrait = f'local-{culture}-{index+1}'
        else:
            name, portrait = local_staff.choose(_culture(campaign, origin), gender,
                                                _seed(f'face3:{state.seed}:{number}:{origin}'),
                                                expanded=state.extension['civil_staff']['schema'] == REGIONAL_SCHEMA)
        person.update(origin=origin, gender=gender, name=name, portrait=portrait)
    return person


@lru_cache(maxsize=4096)
def _identity_template(seed, number, names, legacy, legacy_portrait, previous=False, expanded=True):
    random = _seed(f'{SCHEMA}:person:{seed}:{number}')

    def draw():
        nonlocal random
        random = _step(random)
        return random

    for _ in range(100):
        name = _SURNAMES[draw() % len(_SURNAMES)] + _FIRST[draw() % len(_FIRST)] + _LAST[draw() % len(_LAST)]
        if name not in names:
            break
    else:
        raise ValueError('Civil staff name pool unavailable')
    health = 60 + draw() % 21
    portrait_roll = draw()
    specialty = SPECIALTIES[draw() % len(SPECIALTIES)]
    martial_strength = 10 + draw() % 26
    intellect_roll = draw()
    # Keep the old identity/virtue stream. Only the private per-person generator
    # advances for politics, never the recruitment or campaign random streams.
    profile = dict(health_max=health, martial_strength=martial_strength,
                   intellect=60 + intellect_roll % 26, virtue=60 if legacy else 60 + draw() % 11)
    if legacy:
        profile['intellect'] = 40 + intellect_roll % 26
    elif previous:
        profile['intellect'] = max(40 + intellect_roll % 26, 60 + intellect_roll % 31)
    else:
        profile['politics'] = 60 + draw() % 26
    person = dict(id=f'clerk-{number:06d}', name=name, specialty=specialty, profile=profile)
    if legacy or legacy_portrait:
        person['portrait'] = LEGACY_PORTRAITS[portrait_roll % len(LEGACY_PORTRAITS)]
    else:
        # A separate draw leaves names, abilities and the appearance RNG intact.
        gender_roll = _seed(f'{SCHEMA}:gender:{seed}:{number}') % 10
        gender = 'male' if gender_roll < 7 else 'female'
        portraits = PREVIOUS_POOLS[gender]
        portrait = (local_staff.home_face(gender, portrait_roll) if expanded else
                    portraits[portrait_roll % len(portraits)])
        person.update(gender=gender, portrait=portrait)
    return person


def debut_age(person):
    return 15 + _seed(f'debut:{person["id"]}:{person["name"]}') % 6


def lifespan(draw, minimum=60):
    """Integer weights 46,45,...,1. Condition on surviving to the match date."""
    width = 106 - minimum
    ticket = draw % (width * (width + 1) // 2)
    while ticket >= width:
        ticket -= width
        width -= 1
    return 106 - width


def age_at(person, month):
    if 'birth_month' in person:
        return (month - person['birth_month']) // 12
    if 'match_birth' in person:
        return (month - person['match_birth']) // 12
    if person.get('life_version') == 2:
        return debut_age(person) + (month - person['offered_month']) // 12
    return month // 12 - _birth_year(person)


def person_age(game, state, key, month):
    person = state.extension['civil_staff']['people'].get(key)
    if person:
        return age_at(person, month)
    year = game.person_definition(state, key).birth_year
    return month // 12 - year if year and month // 12 >= year else None


def _life_draw(person):
    return _seed(f'{SCHEMA}:life:{person["id"]}:{person["name"]}')


def _birth_year(person):
    if 'birth_month' in person:
        return person['birth_month'] // 12
    if 'match_birth' in person:
        return person['match_birth'] // 12
    debut = debut_age(person) if person.get('life_version') == 2 else 20 + _life_draw(person) % 16
    return max(1, person['offered_month'] // 12 - debut)


def death_year(person):
    birth = _birth_year(person)
    if person.get('life_version') == 2:
        start = person.get('match_start', person['offered_month']) // 12
        years = lifespan(_life_draw(person), max(60, start - birth + 1))
    else:
        # Descendants and existing hires/offers retain the original lifetime draw.
        years = 60 + (_life_draw(person) >> 8) % 16
    return min(400, birth + years)


def definition(person):
    birth = _birth_year(person)
    service = birth + 15 if 'birth_month' in person else person['offered_month'] // 12
    death = death_year(person)
    return PersonDefinition(person['id'], person['name'], birth, service, death,
                            'fictional_generated_life; not_historical')


def officer_profile(person):
    profile = person['profile'].copy()
    rolled = {k:profile.pop(k) for k in ('politics','leadership') if k in profile}
    affinity = _seed(f'{SCHEMA}:affinity:{person["id"]}:{person["name"]}') % 3
    return OfficerProfile(**profile, terrain_affinity=affinity,
        source_stats=rolled, basis={key: 'fixed_generated_profile; not_historical'
        for key in (*profile, 'terrain_affinity', *rolled)})


def runtime_view(state, person):
    result = dict(person) if view_transport.encoding() else deepcopy(person)
    result['age'] = age_at(person, month_index(state))
    status = state.extension.get('civil_staff', {}).get('discharges', {}).get(person['id'])
    if status:
        result['discharge'] = status
    officer = state.officers.get(person['id'])
    if officer is not None:
        chronology = definition(person)
        result.update(profile=dict(health_max=officer.profile.health_max,
            martial_strength=officer.profile.martial_strength,
            intellect=officer.profile.intellect, virtue=officer.profile.virtue, politics=officer.profile.politics,
            terrain_affinity=officer.profile.terrain_affinity), health=officer.health,
            troops=officer.troops, experience=officer.experience, loyalty=officer.loyalty,
            alive=officer.alive, faction_id=officer.faction_id,
            weapon_id=officer.weapon_id, armor_id=officer.armor_id,
            chronology=dict(birth_year=chronology.birth_year,
                service_year=chronology.service_year, death_year=chronology.death_year))
        if 'leadership' in person['profile']:
            result['profile']['leadership'] = officer.profile.leadership
    else:
        result.update(loyalty=None, alive=True, faction_id=None,
                      profile=dict(person['profile'], politics=officer_profile(person).politics))
    return result


def _unassigned_city(state, ident, fallback):
    prisoner = state.extension.get('diplomacy', {}).get('prisoners', {}).get(ident)
    if prisoner is not None:
        return prisoner['city']
    return state.extension.get('free_locations', {}).get(ident, fallback)


def sync_people(state):
    """Location/owner are views of normal officer membership, never city capture."""
    pool = state.extension['civil_staff']
    locations = {ident: city.id for city in state.cities.values() for ident in city.roster.officer_ids}
    for ident, person in pool['people'].items():
        officer = state.officers.get(ident)
        if officer is None:
            continue
        owner = officer.faction_id or 'neutral'
        if person['owner'] != owner:
            person['working'] = False
        person['owner'] = owner
        person['city'] = locations.get(ident, _unassigned_city(state, ident, person['city']))
        person['action_turn'] = state.extension.get('officer_actions', {}).get(ident, 0)
        if not officer.alive or officer.faction_id in (None, 'neutral'):
            person['working'] = False


def _person_details(person, **extra):
    return dict(staff_id=person['id'], name=person['name'],
                portrait=person['portrait'], **extra)


def _emit(campaign, state, kind, city, *, person=None, factions=None, **details):
    factions = factions if factions is not None else [city.owner]
    if state.player not in factions:
        return
    if person is not None:
        details = _person_details(person, **details)
    campaign._emit_event(state, kind, city_ids=[city.id], person_ids=[],
                         factions=factions,
                         details=details, audience='world')


def _leadership(state, number):
    # Center the new independent roll on the historical fallback for clerks.
    from .battle_command import NEUTRAL
    return NEUTRAL - 10 + _seed(f'local-command:{state.seed}:{number}') % 21


def complete_profile(state, number, person):
    """The same deterministic command rating for clerk offers and generated matches."""
    if 'politics' in person['profile'] and 'gender' in person:
        person['profile']['leadership'] = _leadership(state, number)
    return person


def new_candidate(campaign, state, site, rates=None):
    pool = state.extension['civil_staff']
    number = pool['next_id']
    if number > 1000000:
        return
    if 'households' in state.extension:
        from . import households
        if rates is None:
            rates = []
        if not rates:
            rates.append(households.female_rate(state))
        person = households.recruit(campaign, state, number, site, rates[0])
    else:
        person = _recruit_record(campaign, state, number, site)
    complete_profile(state, number, person)
    pool['next_id'] += 1
    m = month_index(state)
    person.update(health=person['profile']['health_max'], troops=0, experience=0,
                  life_version=2, offered_month=m, expires_month=m + RULES['candidate_months'])
    return person


def _offer(campaign, state, city, row, reason, rates=None):
    person = new_candidate(campaign, state, city.id, rates)
    if person is None:
        return
    row['candidate'] = person
    row['misses'] = 0
    if reason != 'opening':
        _emit(campaign, state, 'staff_candidate', city, person=person, reason=reason)


def _in_battle(state, city_id):
    return bool(state.battle and city_id in (state.battle['source'], state.battle['target']))


def _active(campaign, state, city):
    return city.owner in campaign.catalog.factions and city.owner not in state.extension.get('ended_factions', [])


def _expire(campaign, state, city, row, reason, *, cooldown=True, previous=None):
    person = row['candidate']
    if person is None:
        return
    owner = previous or city.owner
    clerk_pool.file(state.extension['civil_staff'],owner,city.id,person)
    row['candidate'] = None
    if cooldown:
        row['cooldown_until_month'] = max(row['cooldown_until_month'], month_index(state) + RULES['cooldown_months'])
    _emit(campaign, state, 'staff_expired', city, person=person, factions=[owner], reason=reason)


def _base_income(campaign, city_id, state):
    rules = campaign.catalog.data['rules']
    return campaign.catalog.data.get('city_income', {}).get(city_id,
        dict(gold=rules.get('monthly_gold_income', 0), grain=rules.get('monthly_grain_income', 0), reserves=0))


def settle_payroll(campaign, state):
    pool, m = state.extension['civil_staff'], month_index(state)
    if pool['last_payroll_month'] == m:
        return
    pool['last_payroll_month'] = m
    previous = state.extension.pop(payroll.FIELD, {}).get('shortfalls', {})
    from . import fiscal
    if fiscal.enabled(state):
        fiscal.in_kind(campaign, state)
    shortfalls = {}
    summary = dict(amount=0, paid=0, grain_amount=0, grain_paid=0, bonus=dict(gold=0, grain=0, reserves=0),
                   counts=dict(staff=0, total_unpaid=0, cities=0))
    first_city = None
    sync_people(state)
    for key, city in sorted(state.cities.items()):
        employees = [pool['people'][ident] for ident in city.roster.officer_ids if ident in pool['people']
                     and ident not in pool.get('discharges', {})
                     and state.officers[ident].alive and state.officers[ident].faction_id == city.owner]
        if not _active(campaign, state, city):
            for person in employees:
                person['working'] = False
            continue
        receipts = payroll.pay_city(state, city, previous, shortfalls)
        if not employees:
            continue
        legacy_bonus = 'domestic' not in state.extension
        base = _base_income(campaign, key, state) if legacy_bonus else {}
        contributions = dict(gold=0, grain=0, reserves=0)
        staff_receipts = []
        for person in employees:
            receipt = receipts.get(person['id'])
            if receipt is not None:
                staff_receipts.append(receipt)
            if receipt and (receipt['gold_paid'] < receipt['gold'] or receipt['grain_paid'] < receipt['grain']):
                person['unpaid_months'] += 1
                person['working'] = False
                continue
            person.update(paid_month=m, unpaid_months=0, working=True)
            field = dict(commerce='gold', farming='grain', recruitment='reserves')[person['specialty']]
            # The delegation system replaces this legacy per-person bonus.
            if legacy_bonus:
                contributions[field] += int(base.get(field, 0)) * (2 + person['profile']['intellect'] // 20) // 100
        bonus = {field: min(amount, int(base.get(field, 0)) * RULES['income_bonus_cap_percent'] // 100)
                 for field, amount in contributions.items()}
        for field, amount in bonus.items():
            if field == 'grain':
                grain_rotation.crop(state, city, amount)
            setattr(city, field, getattr(city, field) + amount)
        state.soldiers['recruited'] += bonus['reserves']
        if city.owner == state.player and staff_receipts:
            first_city = first_city or city
            summary['amount'] += sum(receipt['gold'] for receipt in staff_receipts)
            summary['paid'] += sum(receipt['gold_paid'] for receipt in staff_receipts)
            summary['grain_amount'] += sum(receipt['grain'] for receipt in staff_receipts)
            summary['grain_paid'] += sum(receipt['grain_paid'] for receipt in staff_receipts)
            for field, amount in bonus.items():
                summary['bonus'][field] += amount
            summary['counts']['staff'] += len(staff_receipts)
            summary['counts']['total_unpaid'] += sum(not p['working'] for p in employees)
            summary['counts']['cities'] += 1
    if shortfalls:
        state.extension[payroll.FIELD] = dict(last_turn=state.turn - 1, shortfalls=shortfalls)
    if first_city is not None:
        _emit(campaign, state, 'staff_salary', first_city, **summary)
    if state.extension.get(fiscal.FIELD) in (3, 4):
        from . import grain_flow
        grain_flow.balance(campaign,state)


def change_service(game, state, data, *, rehire=False):
    """A local clerk can leave without a book. Keep the same runtime and family IDs."""
    if set(data) != {'city', 'staff'} or type(data['staff']) is not str:
        raise GameError('請指定本城地方文吏。')
    city = game._owned_city(state, data['city'])
    key = data['staff']
    pool = state.extension['civil_staff']
    person = pool['people'].get(key)
    officer = state.officers.get(key)
    released = pool.get('discharges', {})
    if (not person or 'birth_month' in person or person['city'] != city.id or not officer
            or not officer.alive or key in state.extension['leaders'].values()):
        raise GameError('只能辦理本城在世的地方文吏。')
    if rehire:
        if (released.get(key) != 'local' or officer.faction_id is not None
                or state.extension['free_locations'].get(key) != city.id):
            raise GameError('此人不在本城離職名冊。')
        if city.gold < RULES['hire_gold'] or city_occupancy(state, city) >= game.catalog.rules.city_officer_capacity:
            raise GameError('請先備妥雇金與空位。')
        if city_count(state, city.id) >= target(game, city.id):
            raise GameError(_ERRORS['staff_limit'])
        command_books.spend(state, city, 'rehire_staff')
        city.gold -= RULES['hire_gold']
        del state.extension['free_locations'][key]
        del released[key]
        if not released:
            del pool['discharges']
        officer.faction_id = city.owner
        city.roster.officer_ids.append(key)
        person.update(owner=city.owner, working=True, paid_month=month_index(state), unpaid_months=0)
        return
    if key in released or officer.faction_id != city.owner or key not in city.roster.officer_ids:
        raise GameError('此人已離職或不屬於本城。')
    person.update(working=False, unpaid_months=0)
    pool.setdefault('discharges', {})[key] = 'returning'


def _finish_discharges(game, state, pool):
    # Campaign.command reconciles this before payroll and appointments. An
    # escort keeps its party intact until arrival, but pay ends immediately.
    released = pool.get('discharges')
    if not released:
        return
    away = None
    for key, status in list(released.items()):
        officer = state.officers[key]
        if not officer.alive or key in state.extension.get('diplomacy', {}).get('prisoners', {}):
            del released[key]
            continue
        if status == 'local':
            if officer.faction_id is not None:
                del released[key]
            continue
        if away is None:
            away = game._march_ids(state)
        if key in away:
            continue
        city = state.cities[pool['people'][key]['city']]
        if key in city.roster.officer_ids:
            city.roster.officer_ids.remove(key)
            city.reserves += officer.troops
            officer.troops = 0
            officer.faction_id = None
            state.extension['free_locations'][key] = city.id
        if key in state.extension['free_locations']:
            released[key] = 'local'
            pool['people'][key]['owner'] = 'neutral'
        else:
            del released[key]
    if not released:
        del pool['discharges']


def synchronize(campaign, state, *, opening=False, monthly=False, checks=True):
    """Synchronize after a successful command; never call from a GET/view.

    Arrival phases postpone only monthly candidate checks. Payroll still runs
    once, then the arrivals command can complete the previously deferred check.
    """
    pool = state.extension['civil_staff']
    m, tick = month_index(state), _tick(state)
    sync_people(state)
    _finish_discharges(campaign, state, pool)
    incoming = _incoming_transfers(state)
    changes = {}
    for key, city in sorted(state.cities.items()):
        if key not in pool['cities']:
            pool['cities'][key] = _ledger(state, city)
        row = pool['cities'][key]
        if row['owner'] != city.owner:
            previous = row['owner']
            row.update(owner=city.owner, owner_since_tick=tick,
                       shortage_since_month=m, zero_since_tick=None, misses=0)
            changes[previous] = city.owner
            _expire(campaign, state, city, row, 'owner_changed', cooldown=False, previous=previous)
        count = _effective_count(state, city, incoming)
        limit = target(campaign, key)
        if count >= limit:
            row.update(shortage_since_month=None, zero_since_tick=None, misses=0)
            _expire(campaign, state, city, row, 'filled')
        else:
            if row['shortage_since_month'] is None:
                row['shortage_since_month'] = m
            if count == 0:
                if row['zero_since_tick'] is None:
                    row['zero_since_tick'] = tick
            else:
                row['zero_since_tick'] = None
        if row['candidate'] and row['candidate']['expires_month'] <= m:
            _expire(campaign, state, city, row, 'expired')
        if not _active(campaign, state, city):
            _expire(campaign, state, city, row, 'inactive', cooldown=False)
    if changes or (monthly and pool['last_payroll_month'] != m):
        clerk_pool.reconcile(campaign, state, changes)
    if not checks:
        return
    if monthly and pool['last_payroll_month'] != m:
        settle_payroll(campaign, state)
    if state.phase in {'arrivals', 'finished'}:
        return
    if not opening and state.day != 1:
        return
    first_number = pool['next_id']
    rates = []
    rim_offers = []
    for key, city in sorted(state.cities.items()):
        row = pool['cities'][key]
        if row['last_checked_month'] == m:
            continue
        row['last_checked_month'] = m
        count, limit = _effective_count(state, city, incoming), target(campaign, key)
        if (not _active(campaign, state, city) or _in_battle(state, key)
                or count >= limit or row['candidate'] is not None
                or row['cooldown_until_month'] > m
                or city_count(state, key) >= limit
                or city_occupancy(state, city) >= campaign.catalog.rules.city_officer_capacity):
            continue
        if opening and key in ADMIN_SEATS:
            rim_offers.append(key)
            continue
        if opening and count == 0:
            _offer(campaign, state, city, row, 'opening', rates)
            continue
        if count == 0:
            if tick - max(row['owner_since_tick'], row['zero_since_tick']) >= 3:
                _offer(campaign, state, city, row, 'empty_city', rates)
            continue
        if row['shortage_since_month'] is None or m - row['shortage_since_month'] < RULES['shortage_months']:
            continue
        # The ordinary observation window first gives existing historical
        # candidates time to be recruited. There is no permanent global block.
        if row['misses'] >= RULES['guaranteed_after_misses']:
            _offer(campaign, state, city, row, 'guaranteed', rates)
        elif _draw(pool) % 100 < (RULES['single_probability'] if count == 1 else RULES['large_probability']):
            _offer(campaign, state, city, row, 'ordinary', rates)
        else:
            row['misses'] += 1
    # Once per opening, after ordinary vacancies. Preserve earlier clerk IDs
    # and keep each locale's offers consecutive so its names don't repeat.
    for key in sorted(rim_offers, key=lambda k: (k in silk_road.SITES, _culture(campaign,k), k)):
        _offer(campaign, state, state.cities[key], pool['cities'][key], 'opening', rates)
    if pool['next_id'] != first_number:
        groups = clerk_pool.trim(campaign, state, notify=not opening)
        if opening:
            # Announce only retained offers. Keep the scenario introduction.
            from .events import LIMIT
            for entry in groups[state.player][-clerk_pool.LIMIT:]:
                if len(state.extension.get('events', {}).get('items', ())) >= LIMIT:
                    break
                _emit(campaign, state, 'staff_candidate', state.cities[entry['site']],
                      person=entry['person'], reason='opening')


def _blocked_reason(campaign, state, city, owner):
    pool = state.extension['civil_staff']
    row = pool['cities'][city.id]
    if city.owner != owner or not _active(campaign, state, city):
        return 'not_owned'
    if (owner == state.player and state.phase != 'city') or (owner != state.player and state.phase != 'ai'):
        return 'wrong_phase'
    if _in_battle(state, city.id):
        return 'battle'
    if not command_books.can_spend(state, owner, 'hire_staff'):
        return 'command_books'
    if row['candidate'] is None or row['candidate']['expires_month'] <= month_index(state):
        return 'no_candidate'
    if city_occupancy(state, city) >= campaign.catalog.rules.city_officer_capacity:
        return 'city_full'
    if city_count(state, city.id) >= target(campaign, city.id):
        return 'staff_limit'
    if _effective_count(state, city) >= target(campaign, city.id):
        return 'not_needed'
    if city.gold < RULES['hire_gold']:
        return 'insufficient_gold'
    return None


_ERRORS = dict(not_owned='请选择本方城池。', wrong_phase='当前不能雇用地方文吏。',
    battle='交战城池不能雇用地方文吏。', command_books='本勢力命令書不足。',
    no_candidate='本城暂无有效的文吏候选。', city_full='本城人员已达容量上限。',
    staff_limit='本城地方文吏已达上限。', not_needed='本城编制已足，无需补充文吏。',
    insufficient_gold='雇用地方文吏需要60金钱。')


def hire(campaign, state, city_id, candidate_id, owner):
    if not isinstance(city_id, str) or city_id not in state.cities:
        raise GameError('请选择本方城池。')
    city = state.cities[city_id]
    reason = _blocked_reason(campaign, state, city, owner)
    if reason:
        raise GameError(_ERRORS[reason])
    pool = state.extension['civil_staff']
    row = pool['cities'][city_id]
    candidate = row['candidate']
    if not isinstance(candidate_id, str) or candidate_id != candidate['id']:
        raise GameError('文吏候选已更新，请重新选择。')
    row['candidate'] = None
    row['cooldown_until_month'] = month_index(state) + RULES['cooldown_months']
    row['misses'] = 0
    return employ(campaign,state,city,candidate)


def employ(campaign, state, city, candidate, *, pooled=False, local=False):
    pool = state.extension['civil_staff']
    owner, city_id = city.owner, city.id
    person = deepcopy(candidate)
    if pooled:
        person['pooled'] = True
    person.update(city=city_id, owner=owner, hired_month=month_index(state),
                  paid_month=month_index(state), unpaid_months=0, working=True, action_turn=0)
    pool['people'][person['id']] = person
    profile = definition(person)
    if state.extension.get('lifespan') == 'none' and profile.death_year < state.year:
        profile = replace(profile, death_year=400)
    state.officers[person['id']] = initialize_officer(profile, person['id'],
        officer_profile(person), year=state.year, faction_id=owner, loyalty=80, rules=campaign.catalog.rules,
        resolve_death_year=True)
    if local:
        key = person['id']
        person.update(owner='neutral',working=False)
        state.officers[key].faction_id = None
        pool.setdefault('discharges', {})[key] = 'local'
        state.extension['free_locations'][key] = city_id
    else:
        city.roster.officer_ids.append(person['id'])
        city.gold -= RULES['hire_gold']
        command_books.spend(state, city, 'hire_staff')
    # Automatic faction work can visit the armory or treasury again before the
    # enclosing command's final synchronization. Register the new person now,
    # so that closing synchronization cannot overwrite a same-turn purchase.
    if 'equipment' in state.extension:
        from . import equipment
        equipment.register(campaign, state, state.officers[person['id']])
    if local:
        return person
    if 'treasury' in state.extension:
        from . import treasures
        treasures.synchronize(campaign, state)
    _emit(campaign, state, 'staff_hired', city, person=person, amount=RULES['hire_gold'], reason='hired')
    return person


def reject(campaign, state, city_id, candidate_id, owner):
    if not isinstance(city_id, str) or city_id not in state.cities:
        raise GameError('请选择本方城池。')
    city = state.cities[city_id]
    if (city.owner != owner or not _active(campaign, state, city)
            or (owner == state.player and state.phase != 'city')
            or (owner != state.player and state.phase != 'ai') or _in_battle(state, city.id)):
        raise GameError('当前不能谢绝地方文吏。')
    row = state.extension['civil_staff']['cities'][city_id]
    person = row['candidate']
    if person is None or not isinstance(candidate_id, str) or candidate_id != person['id'] or person['expires_month'] <= month_index(state):
        raise GameError('文吏候选已更新，请重新选择。')
    row['candidate'] = None
    row['cooldown_until_month'] = month_index(state) + RULES['cooldown_months']
    row['misses'] = 0
    _emit(campaign, state, 'staff_declined', city, person=person, reason='declined')


def view(campaign, state):
    result = dict(rules=deepcopy(RULES), current_month=month_index(state) if state else
                  campaign.catalog.data['start_year'] * 12 + campaign.catalog.data['start_month'] - 1,
                  cities={}, people=[], faction_counts={key: 0 for key in campaign.catalog.factions})
    if state is None or 'civil_staff' not in state.extension:
        return result
    pool = state.extension['civil_staff']
    incoming = _incoming_transfers(state)
    encoded = ({key: runtime_view(state, person) for key, person in pool['people'].items()}
               if view_transport.encoding() else None)
    former = {}
    for ident, status in pool.get('discharges', {}).items():
        if status == 'local':
            person = pool['people'][ident]
            former.setdefault(person['city'], []).append(encoded[ident] if encoded is not None
                                                        else runtime_view(state, person))
    for key, city in state.cities.items():
        row = pool['cities'][key]
        employees = [(encoded[ident] if encoded is not None else runtime_view(state, pool['people'][ident])) for ident in sorted(
            i for i in city.roster.officer_ids if i in pool['people'] and state.officers[i].alive)]
        count, effective, limit = len(employees), _effective_count(state, city, incoming), target(campaign, key)
        paid = sum('discharge' not in p for p in employees)
        reason = _blocked_reason(campaign, state, city, state.player)
        rejectable = (row['candidate'] is not None and row['candidate']['expires_month'] > month_index(state)
                      and city.owner == state.player and state.phase == 'city' and not _in_battle(state, key))
        free = campaign._free_candidates(state, city) if city.owner == state.player else []
        available = any(p['working'] and p['health'] > 0 for p in employees)
        result['cities'][key] = dict(target=limit, minimum=limit, limit=limit, count=count,
            staff_count=count, officer_count=_historical_count(state, city),
            occupancy=city_occupancy(state, city), effective_count=effective,
            need=max(0, limit-effective), candidate=(dict(deepcopy(row['candidate']), age=age_at(row['candidate'], month_index(state)))
                                                   if row['candidate'] else None), employees=employees,
            can_hire=reason is None, blocked_reason=reason,
            can_reject=rejectable, monthly_salary=paid * RULES['monthly_salary'],
            monthly_salary_grain=paid * RULES['monthly_salary_grain'],
            cooldown_until_month=row['cooldown_until_month'],
            can_search=bool(available and free and city.owner == state.player and state.phase == 'city'
                            and command_books.can_spend(state, city.owner, 'staff_recruit') and not _in_battle(state, key)
                            and city.gold >= campaign.catalog.data['rules']['recruit_officer_gold']
                            and city_occupancy(state, city) < campaign.catalog.rules.city_officer_capacity),
            search_targets=list(free))
        if key in former:
            result['cities'][key].update(former=former[key], can_rehire=bool(
                city.owner == state.player and state.phase == 'city' and count < limit
                and city.gold >= RULES['hire_gold'] and command_books.can_spend(state, city.owner, 'rehire_staff')
                and city_occupancy(state, city) < campaign.catalog.rules.city_officer_capacity))
        if city.owner in result['faction_counts']:
            result['faction_counts'][city.owner] += count
    result['candidates'] = clerk_pool.view(campaign,state)
    result['people'] = list(encoded.values()) if encoded is not None else [runtime_view(state, p) for p in pool['people'].values()]
    return result


def migrate_profiles(campaign, state):
    """Upgrade valid old profiles during load without consuming either RNG."""
    migrations = validate(campaign, state, allow_legacy_profiles=True)
    if clerk_pool.FIELD not in state.extension['civil_staff']:
        clerk_pool.trim(campaign, state, notify=False)
    if not migrations:
        return
    from . import facilities, treasures
    # Check the saved learning and governor records before changing the stats
    # they derive from. Only automatic governor selection may then change.
    facilities.validate(campaign, state)
    treasures.validate(campaign, state)
    study = state.extension['facilities']['study']
    for person, profile in migrations:
        person['profile'] = profile
        ident = person['id']
        officer = state.officers.get(ident)
        if officer is None:
            continue
        if ident in study:
            ceiling = facilities.RULES['study_cap'] if state.extension['facilities']['schema'] == facilities.scholarship.LEGACY else facilities.scholarship.CAP
            remaining = ceiling - profile['intellect']
            if remaining > 0:
                study[ident] = min(study[ident], remaining)
            else:
                del study[ident]
        officer.profile = facilities.learned_profile(state, ident, officer_profile(person))
    treasures.synchronize(campaign, state)


def validate(campaign, state, *, allow_legacy_profiles=False):
    pool = state.extension['civil_staff']
    if (not isinstance(pool, dict) or set(pool) - {'discharges',clerk_pool.FIELD} != {'schema', 'rng', 'next_id', 'cities', 'people', 'last_payroll_month'}
            or pool['schema'] not in (SCHEMA, PREVIOUS_SCHEMA, REGIONAL_SCHEMA)):
        raise ValueError('Civil staff pool schema')
    m, tick = month_index(state), _tick(state)
    if (not isinstance(pool['rng'], dict) or set(pool['rng']) != {'state', 'draws'}
            or not _int(pool['rng']['state'], 1, 0xffffffff)
            or not _int(pool['rng']['draws'], 0, 100000000)
            or not _int(pool['next_id'], 1, 1000001)
            or not _int(pool['last_payroll_month'], 0, m)
            or not isinstance(pool['cities'], dict) or set(pool['cities']) != set(state.cities)
            or not isinstance(pool['people'], dict) or len(pool['people']) > 100000):
        raise ValueError('Civil staff state bounds')
    seen = set()
    migrations = []

    def record(person, employee=False, city_id=None, filed=False):
        fields = _EMPLOYEE_FIELDS if employee else _RECORD_FIELDS
        if employee and 'pooled' in person:
            if person['pooled'] is not True or 'match_birth' in person or 'birth_month' in person:
                raise ValueError('Invalid pooled clerk')
            fields = fields | {'pooled'}
        if not isinstance(person, dict) or set(person) - {'gender','origin','female_rate','birth_month','life_version','match_birth','match_start'} != fields:
            raise ValueError('Civil staff person fields')
        if 'life_version' in person and (not _int(person['life_version'], 2, 2) or 'birth_month' in person):
            raise ValueError('Civil staff chronology')
        if ('match_birth' in person) != ('match_start' in person):
            raise ValueError('Civil staff marriage dates')
        if 'match_birth' in person:
            match = state.extension.get('households', {}).get('matches', {}).get(person['id'])
            if (not employee or not match or 'life_version' not in person or 'female_rate' not in person
                    or not _int(person['match_birth'], 0, m - 15*12)
                    or not _int(person['match_start'], person['match_birth'], m)
                    or person['match_start'] != match['start'] or person['match_birth'] != match['birth']):
                raise ValueError('Civil staff marriage')
        match = _ID.fullmatch(person['id']) if isinstance(person['id'], str) else None
        if match is None or person['id'] in seen:
            raise ValueError('Civil staff ID')
        number = int(match.group(1))
        if not 1 <= number < pool['next_id'] or person['id'] != f'clerk-{number:06d}':
            raise ValueError('Civil staff sequence')
        seen.add(person['id'])
        # Older saves have no origin and retain their exact previous identity.
        origin=person.get('origin')
        if 'origin' in person and (not isinstance(origin,str) or origin not in state.cities
                                   or 'female_rate' not in person and not _culture(campaign, origin)
                                   or 'gender' not in person
                                   or not employee and origin!=city_id):
            raise ValueError('Civil staff origin')
        if 'birth_month' in person:
            from . import households
            if (not employee or origin or 'female_rate' in person or
                    person['id'] not in state.extension.get('households',{}).get('children',{})):
                raise ValueError('Invalid household reference')
            expected = households._child_record(campaign,state,person['id'])
        elif 'female_rate' in person:
            from . import households
            if 'households' not in state.extension or not origin or not _int(person['female_rate'],0,100):
                raise ValueError('Invalid household candidate')
            expected = households.recruit(campaign,state,number,origin,person['female_rate'])
        else:
            expected = _recruit_record(campaign, state, number, origin)
        if 'gender' not in person and 'gender' in expected:
            expected = _immutable_record(campaign, state, number, legacy_portrait=True)
        if ('gender' in person) != ('gender' in expected):
            raise ValueError('Civil staff gender field')
        if any(person.get(k) != v for k, v in expected.items() if k != 'profile'):
            raise ValueError('Civil staff generated identity/profile')
        if 'match_birth' in person:
            # Old matches lack exactly the command rating. Accept only that
            # reproducible profile, then upgrade it in the existing load pass.
            if allow_legacy_profiles and person['profile'] == expected['profile']:
                complete_profile(state, number, expected)
                if 'leadership' in expected['profile']:
                    migrations.append((person, expected['profile']))
                    expected['profile'] = person['profile']
            else:
                complete_profile(state, number, expected)
        elif (isinstance(person['profile'], dict) and 'leadership' in person['profile']
              and 'birth_month' not in person and 'gender' in person):
            expected['profile']['leadership'] = _leadership(state, number)
        if person['profile'] != expected['profile']:
            # Localisation and both portrait generations share the same numeric
            # stream. Accept only a complete, reproducible historical profile.
            if 'birth_month' in person or 'female_rate' in person or not allow_legacy_profiles or (
                    person['profile'] != _immutable_record(campaign, state, number, previous=True)['profile']
                    and ('gender' in person or person['profile'] !=
                         _immutable_record(campaign, state, number, legacy=True)['profile'])):
                raise ValueError('Civil staff generated identity/profile')
            migrations.append((person, expected['profile']))
        if (not _int(person['health'], 0, person['profile']['health_max'])
                or type(person['troops']) is not int or person['troops'] != 0
                or type(person['experience']) is not int or person['experience'] != 0
                or not _int(person['offered_month'], 0, m)
                or person['expires_month'] != person['offered_month'] + RULES['candidate_months']):
            raise ValueError('Civil staff noncombat state')
        if employee:
            if (person['city'] not in state.cities or person['owner'] not in {*campaign.catalog.factions, 'neutral'}
                    or not _int(person['hired_month'], person['offered_month'], m if person.get('pooled') else min(m, person['expires_month']-1))
                    or not _int(person['paid_month'], person['hired_month'], m)
                    or not _int(person['unpaid_months'], 0, m-person['hired_month'])
                    or type(person['working']) is not bool
                    or not _int(person['action_turn'], 0, state.turn)):
                raise ValueError('Civil staff employment')
        elif not filed and person['expires_month'] <= m:
            raise ValueError('Civil staff expired candidate')

    locations = {}
    for key, city in state.cities.items():
        for ident in city.roster.officer_ids:
            if ident in pool['people']:
                locations.setdefault(ident, key)
        row = pool['cities'][key]
        if (not isinstance(row, dict) or set(row) != _CITY_FIELDS or row['owner'] != city.owner
                or not _int(row['owner_since_tick'], 0, tick)
                or row['shortage_since_month'] is not None and not _int(row['shortage_since_month'], 0, m)
                or row['zero_since_tick'] is not None and not _int(row['zero_since_tick'], 0, tick)
                or row['last_checked_month'] is not None and not _int(row['last_checked_month'], 0, m)
                or not _int(row['misses'], 0, RULES['guaranteed_after_misses'])
                or not _int(row['cooldown_until_month'], 0, m+RULES['cooldown_months'])):
            raise ValueError('Civil staff city ledger')
        if row['candidate'] is not None:
            record(row['candidate'], city_id=key)
        if city_occupancy(state, city) > campaign.catalog.rules.city_officer_capacity:
            raise ValueError('Civil staff combined city capacity')
    clerk_pool.validate(campaign, state, record, legacy=allow_legacy_profiles)
    for key, person in pool['people'].items():
        if key != person.get('id'):
            raise ValueError('Civil staff registry identity')
        record(person, employee=True)
        officer = state.officers.get(key)
        from .facilities import learned_profile
        if officer is None or officer.person_id != key or officer.profile != learned_profile(state,key,officer_profile(person)):
            raise ValueError('Civil staff runtime identity/profile')
        actual_city = locations[key] if key in locations else _unassigned_city(state, key, person['city'])
        if person['city'] != actual_city or person['owner'] != (officer.faction_id or 'neutral'):
            raise ValueError('Civil staff runtime location/owner')
        if not officer.alive and person['working']:
            raise ValueError('Dead generated officer is working')
    if {i for i in state.officers if is_generated_ref(i)} != set(pool['people']):
        raise ValueError('Generated runtime/registry set')
    if 'discharges' in pool:
        released = pool['discharges']
        if type(released) is not dict or not released:
            raise ValueError('Invalid discharge register')
        away = campaign._march_ids(state)
        leaders = set(state.extension['leaders'].values())
        for key, status in released.items():
            person = pool['people'].get(key)
            if (not person or 'birth_month' in person or key in leaders or person['working']
                    or not state.officers[key].alive or status not in ('local', 'returning')):
                raise ValueError('Invalid discharged clerk')
            if status == 'local':
                if key in locations or state.extension['free_locations'].get(key) != person['city']:
                    raise ValueError('Invalid discharged residence')
            elif key not in locations or key not in away:
                raise ValueError('Invalid pending discharge')
    return migrations
