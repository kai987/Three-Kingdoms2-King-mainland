"""Opt-in families. No campaign or clerk RNG is consumed by a household."""
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
from itertools import accumulate

from . import (battle_command, clerk_pool, civil_staff as staff, command_books, consort_limits, diplomacy,
               family_portraits as art, diplomatic_terms as prices, marriage_negotiation as treaty, officer_relations, succession, officer_bonds, women_debut)
from .name_book import GIVEN, child_name, surname as _surname
from .officers import initialize_officer
from .strategy import check, check_keys

FIELD = 'households'
AGE = women_debut.SERVICE
MIN_AGE = (AGE, women_debut.DEBUT)
# Minimum age, monthly base conception per mille, total loss per 10,000
# pregnancies. These are game parameters. The last band is open-ended.
RATES = (
    (13, 225, 1580), (16, 225, 1100), (20, 225, 1100), (25, 225, 985),
    (30, 175, 1300), (35, 125, 2085), (40, 50, 3320), (45, 15, 5525),
)
# Relative weights of losses, not 12 independent risks. The supplied
# percentages round to 100.02%. Use all 10002 units without truncating the tail.
LOSS_WEIGHTS = (3143, 2843, 2025, 1074, 337, 142, 117, 93, 92, 46, 45, 45)
LOSS_CUMULATIVE = tuple(accumulate(LOSS_WEIGHTS))
FIRST_LOSS_TURN = 3  # settle (20, 30] days on the third ten-day turn
LAST_LOSS_TURN = FIRST_LOSS_TURN + len(LOSS_WEIGHTS) - 1
TURNS_PER_MONTH = 3
INTERVAL = 28  # ten-day turns from conception
RECOVERY = 2 * TURNS_PER_MONTH
LEGACY_MONTHS = 8
MULTIPLE_DENOMINATOR = 89
BIRTH_AFFINITY = 5
CONSORT_LOYALTY = 5
STATS = ('leadership', 'martial_strength', 'intellect', 'politics', 'virtue')
# Stable portrait IDs including the three additional women in the 5.20 review.
from . import historical_women, marriage_lineage, marriage_register
WOMEN = historical_women.IDS | frozenset(f'san14-candidate-{n:04d}' for n in (
    41,50,101,120,128,129,143,157,163,164,234,249,252,292,318,321,322,383,411,444,457,
    459,471,502,509,520,558,565,580,582,584,622,624,630,636,640,741,750,757,778,779,
    792,800,816,819,825,841,858,864,898,906,936,989)) | {'historical-goguryeo-queen-u', 'world-yamatai-chief'}


def female(state, officer):
    if isinstance(officer.person_id, str) and officer.person_id.startswith('clerk-'):
        return state.extension['civil_staff']['people'][officer.person_id].get('gender') == 'female'
    return officer.person_id in WOMEN


def female_rate(state):
    """One snapshot at the start of an offer batch, including serving clerks."""
    count = women = 0
    for p in state.officers.values():
        if p.alive and p.faction_id not in (None, 'neutral'):
            count += 1
            women += female(state, p)
    share = round(100 * women / count) if count else 50
    return 70 if state.turn <= 36 and share < 50 else max(25, min(75, 100 - share))


def configure(game, state):
    check(FIELD not in state.extension)
    state.extension[FIELD] = dict(version=2, month=staff.month_index(state), couples=[], children={})


def seed_opening(game, state):
    """Once after configure, before importing bonds. No wedding effects, moves or RNG."""
    pool = state.extension[FIELD]
    check(not pool['couples'] and 'opening_version' not in pool and 'social' not in pool)
    pool['opening_version'] = marriage_register.VERSION
    date = state.year * 100 + state.month
    slots = {o.person_id: k for k, o in state.officers.items() if o.alive}
    homes, postings, _ = _household_index(state)
    locations = _locations(game)
    free = state.extension['free_locations']
    for union in marriage_register.DATED:
        if not union.active(date) or union.husband not in slots or union.wife not in slots:
            continue
        parents = [slots[union.husband], slots[union.wife]]
        # A documented family may include unaffiliated officers. Do not assign
        # those officers (or their children) to whoever owns their hometown.
        city = next((postings[k] for k in parents if postings.get(k)), None)
        if not city:
            city = next((homes[o] for k in parents if (o := state.officers[k].faction_id) in homes), None)
        home = city.id if city else next(free[str(k)] for k in parents if str(k) in free)
        origin = art.merge(*(_origin(game, state, k, home, locations) for k in parents))
        pool['couples'].append(dict(parents=parents, start=pool['month'], kind='internal', opening=True,
            owner=city.owner if city else 'neutral', home=home, secondary=union.secondary(date), origin=origin))


def recruit(game, state, number, origin, rate):
    person = staff._immutable_record(game, state, number)
    gender = 'female' if staff._seed(f'gender2:{state.seed}:{number}') % 100 < rate else 'male'
    schema = state.extension['civil_staff']['schema']
    original = schema == staff.SCHEMA
    expanded = schema == staff.REGIONAL_SCHEMA
    culture = staff._culture(game, origin, original=original)
    draw = staff._seed(f'face2:{state.seed}:{number}:{origin}')
    if culture and not original:
        name, portrait = art.local_staff.choose(culture, gender, draw, expanded=expanded)
        person.update(name=name, origin=origin, gender=gender, portrait=portrait, female_rate=rate)
        return person
    if culture:
        ids = (3,4) if gender == 'female' else (0,1,2)
        slot = ids[draw % len(ids)]
        person['name'] = art.local_staff.LEGACY_NAMES[culture][slot]
        old = f'local-{culture}-{slot+1}'
    else:
        pool = staff.PREVIOUS_POOLS[gender]
        old = art.local_staff.home_face(gender, draw) if expanded else pool[draw % len(pool)]
        if gender == 'female':
            person['name'] = person['name'][:2] + GIVEN[gender][draw % len(GIVEN[gender])]
    area = art.region(origin, culture)
    portrait = art.local(area, gender) if not expanded and draw // 17 % 3 == 0 else old
    person.update(origin=origin, gender=gender, portrait=portrait, female_rate=rate)
    return person


def _age_at(game, state, key, month):
    pool = state.extension[FIELD]
    entry = pool['children'].get(key) or pool.get('matches', {}).get(key)
    if entry:
        return (month - entry['birth']) // 12
    return staff.person_age(game, state, key, month) or 0


def _age(game, state, key):
    return _age_at(game, state, key, staff.month_index(state))


def _match_record(game, state, key):
    row = state.extension[FIELD]['matches'][key]
    person = recruit(game, state, int(key[6:]), row['home'], 100 if row['female'] else 0)
    staff.complete_profile(state, int(key[6:]), person)
    return dict(person, life_version=2, match_birth=row['birth'], match_start=row['start'])


def _pending(game, state, key):
    if key in state.extension[FIELD]['children']:
        return _child_record(game, state, key)
    return _match_record(game, state, key)


def _name(game, state, key):
    if key in state.officers:
        return game.person_name(state, key)
    return _pending(game, state, key)['name']


def _female(game, state, key):
    if key in state.officers:
        return female(state, state.officers[key])
    return _pending(game, state, key)['gender'] == 'female'


def _alive(state, key):
    officer = state.officers.get(key)
    if officer:
        return officer.alive
    pool = state.extension[FIELD]
    entry = pool['children'].get(key) or pool.get('matches', {}).get(key)
    return bool(entry and not entry.get('retired'))


def _active(state, row):
    return 'ended' not in row and all(_alive(state, k) for k in row['parents'])


def _busy(state):
    return {k for row in state.extension[FIELD]['couples'] if _active(state, row) for k in row['parents']}


# Canonicalize spelling only for comparison. Keep the father's display spelling.
_VARIANTS = str.maketrans(
    '刘张赵吴陈孙马黄杨许冯郑谢韩钟诸陆邓吕叶顾贾蒋罗苏华迟庞简欧鲜须龙关邹严乔鲁齐颜乐萧卢谭韦阎贺龚万钱汤离',
    '劉張趙吳陳孫馬黃楊許馮鄭謝韓鍾諸陸鄧呂葉顧賈蔣羅蘇華遲龐簡歐鮮須龍關鄒嚴喬魯齊顏樂蕭盧譚韋閻賀龔萬錢湯離')


def kin_index(state):
    # Fixed identifiers only. A generated child must never turn on a historical register.
    return _kin(historical_women.present(state))


@lru_cache(maxsize=4)
def _kin(expanded=False, proposals=False):
    ancestors, siblings, grandparents = defaultdict(set), defaultdict(set), defaultdict(set)
    from itertools import chain
    for kind, a, b in chain(succession._family_rows(), historical_women.family() if expanded else (),
                            marriage_lineage.BLOOD if proposals else ()):
        if kind == 'grandparent':
            grandparents[b].add(a)
        elif kind == 'parent_child':
            ancestors[b].add(a)
        elif kind == 'sibling':
            siblings[a].add(b)
            siblings[b].add(a)
    if proposals:
        for parent, child in marriage_lineage.ADOPTIONS:
            ancestors[child].add(parent)
    for row in officer_relations.policy()['records']:
        if row['kind'] == 'adopted':
            ancestors[row['person_id']].add(row['ruler_id'])
    for parent, children in ((630,(346,348)),(249,(437,)),(163,(945,)),(816,(526,515,516)),(459,(501,))):
        for child in children:
            ancestors[succession._person(child)].add(succession._person(parent))
    return dict(ancestors), dict(siblings), dict(grandparents)


def _identity(state, key):
    return state.officers[key].person_id if key in state.officers else key


def _line(state, key, *, recorded=False, adopted=None):
    """Only compare direct lines and siblings. Shared distant ancestors are allowed."""
    pool = state.extension[FIELD]
    # A newly documented tie bars a new proposal, but must not invalidate a
    # marriage in an older save or rewrite its original social ledger.
    ancestors, siblings, grandparents = _kin(historical_women.present(state), not recorded)
    ident = _identity(state, key)
    if adopted is None:
        adopted = {} if recorded else officer_bonds.adoptive_parents(state)

    def parents(person):
        if person in pool['children']:
            pair = pool['children'][person]['pair']
            direct = {_identity(state, k) for k in pool['couples'][pair]['parents']}
        else:
            direct = ancestors.get(person, set())
        return direct | {adopted[person]} if person in adopted else direct
    direct = parents(ident)
    seen, todo = set(), list(direct.union(grandparents.get(ident, ())))
    while todo:
        person = todo.pop()
        if person not in seen:
            seen.add(person)
            todo.extend(parents(person).union(grandparents.get(person, ())) - seen)
    return dict(identity=ident, kin=sorted(seen.union(siblings.get(ident, ()))), parents=sorted(direct))


# The neutral starting score also permits a renewed union. Legacy games
# without a relationship graph only store preference hints, not live scores.
MARRIAGE_BOND = 50


def _compatible(a, b):
    return (a['female'] != b['female'] and a['surname'] != b['surname']
            and a['identity'] not in b['kin'] and b['identity'] not in a['kin']
            and not set(a['parents']).intersection(b['parents'])
            and (a.get('owner') != b.get('owner') or not a.get('bond_required')
                 or 50 + a.get('bonds', {}).get(str(b['key']), 0) >= MARRIAGE_BOND))


def _candidate(game, state, key, city, age, woman, *, wife=False, used=0, limit=0, pending=None, recorded=False, adopted=None):
    name = pending['name'] if pending else game.person_name(state, key)
    entry = dict(key=key, city=city.id, owner=city.owner, age=age, female=woman,
                 name=name, surname=historical_women.SURNAMES.get(_identity(state,key),_surname(name)).translate(_VARIANTS), wife=wife,
                 used=used, limit=limit, **_line(state, key, recorded=recorded, adopted=adopted))
    if pending:
        entry.update(portrait=pending['portrait'], profile=dict(pending['profile']))
    return entry


def _homes(state):
    result = {}
    for city in state.cities.values():
        if city.owner != 'neutral' and (city.owner not in result or city.id < result[city.owner].id):
            result[city.owner] = city
    return result


def _residence(state, union, homes, *, child=True):
    # Do not rewrite the original family home: it seeds portraits and identifies
    # recruited spouses. Only children awaiting service follow the paternal home.
    if child and 'ended' in union:
        custody = union['ended']
        father = state.officers.get(union['parents'][0])
        owner = father.faction_id if father and father.alive and father.faction_id in homes else custody['owner']
        city = state.cities[custody['home']]
        if owner in homes:
            return city if city.owner == owner else homes[owner]
        if city.owner != 'neutral':
            return city
    owner = union['owner']
    if owner not in homes:
        owner = next((p.faction_id for k in union['parents'] if (p := state.officers.get(k))
                      and p.alive and p.faction_id in homes), None)
    home = state.cities[union['home']]
    return home if home.owner == owner else homes.get(owner)


def _candidates(game, state, *, ai_owners=None, homes=None, away=None, locations=None, local=False,
                hostile=None, members=None):
    pool = state.extension[FIELD]
    wives, occupied, used = set(), set(), Counter()
    active = []
    adopted = officer_bonds.adoptive_parents(state)
    preferences = defaultdict(dict)
    data=officer_bonds.graph(state)
    if data:
        for link in data['edges'].values():
            a,b=link['a'],link['b']
            preferences[a][str(b)] = preferences[b][str(a)] = link['value']-50
    for row in pool['couples']:
        if not data and row.get('ended', {}).get('reason') == 'repudiate':
            a,b = row['parents']
            score = preferences[a].get(str(b),0) - PERSONAL_LOSS
            preferences[a][str(b)] = preferences[b][str(a)] = score
        if _active(state, row):
            if row['kind'] in ('history', 'treaty'):
                active.append(row)
            husband, wife = row['parents']
            occupied.add(wife)
            if row.get('secondary'):
                used[husband] += 1
            else:
                wives.add(husband)
    def eligible(key, *args, **kwargs):
        entry = _candidate(game,state,key,*args,adopted=adopted,**kwargs)
        if key in preferences:
            entry['bonds'] = preferences[key]
            if data:
                entry['bond_required'] = True
        return entry

    if away is None:
        away = game._march_ids(state)
    leaders = set(state.extension['leaders'].values())
    inherited = {}
    limits = consort_limits.allowances(game, state, adopted=adopted, used=used, inherited=inherited)
    if members is not None:
        # A full household drops out of the picker but still needs its current
        # quota in the family list, including after demotion or loss of office.
        for key in wives | used.keys():
            if key in members and members[key]['serving']:
                members[key].update(used=used[key], limit=consort_limits.capacity(state, key, limits))
                if key in inherited:
                    members[key]['inherited_limit'] = inherited[key]
    dynasty = set()
    if local or ai_owners is not None:
        allowed = {state.player} if local else ai_owners
        homes = homes or _homes(state)
    else:
        if locations is None:
            homes, locations, _ = _household_index(state)
        if hostile is None:
            _, hostile = diplomacy.active_conflicts(state)
        blocked = treaty.partners(state, state.player, active, locations)
        allowed = {owner for owner in homes if owner not in blocked
                   and (owner, state.player) not in hostile and (state.player, owner) not in hostile}
        dynasty = treaty.dynasties(game, state, allowed, locations, adopted)
    for city in sorted(state.cities.values(), key=lambda c: c.id):
        if city.owner not in allowed:
            continue
        for key in city.roster.officer_ids:
            if key in occupied or key in away:
                continue
            if ai_owners is None and city.owner != state.player and key not in dynasty:
                continue
            officer = state.officers[key]
            if not officer.alive or not officer.health or officer.faction_id != city.owner:
                continue
            woman = female(state, officer)
            age = _age(game, state, key)
            if age < MIN_AGE[woman]:
                continue
            limit = 0 if woman else consort_limits.capacity(state, key, limits)
            if key in wives and used[key] >= limit:
                continue
            eligible_house = (ai_owners is None and key in dynasty and age >= AGE
                              and (key in leaders or (key not in wives and not used[key])))
            if ai_owners is None and city.owner != state.player and not eligible_house:
                continue
            person = eligible(key, city, age, woman, wife=key in wives, used=used[key], limit=limit)
            if not woman and key in inherited:
                person['inherited_limit'] = inherited[key]
            if eligible_house:
                person.update(treaty.person_terms(officer, dynasty[key]))
            yield person
    # Candidates may only be selected by an existing member of their own realm.
    owners = ai_owners if ai_owners is not None else {state.player}
    registry = state.extension['civil_staff']
    offerings = clerk_pool.index(registry, owners)
    for owner in sorted(owners):
        if owner not in homes:
            continue
        waiting = registry.get(clerk_pool.FIELD,{}).get(owner,{}).get('waiting',[])
        for entry in offerings[owner] + waiting:
            person, site = entry['person'], entry['site']
            woman = person.get('gender') == 'female'
            age = staff.age_at(person,staff.month_index(state))
            if age < MIN_AGE[woman]:
                continue
            city = state.cities[site]
            yield dict(_candidate(game,state,person['id'],city if city.owner==owner else homes[owner],
                                  age,woman,pending=person,adopted=adopted),pool_only=True,site=site)
    for ref, posting in state.extension.get(women_debut.FIELD, {}).items():
        key = int(ref)
        city = women_debut.residence(state, posting, homes)
        if (_age(game, state, key) < MIN_AGE[1] or city.owner not in allowed
                or key in occupied or not state.officers[key].health
                or (ai_owners is None and city.owner != state.player and key not in dynasty)):
            continue
        person = eligible(key, city, _age(game, state, key), True)
        person['uncommissioned'] = True
        if key in dynasty:
            person.update(treaty.person_terms(state.officers[key], dynasty[key]))
        yield person
    if ai_owners is not None:
        return
    if not local:
        for key, city, origin, reason in treaty.recruits(game, state):
            officer = state.officers[key]
            if (key in occupied or key in wives or used[key] or key in away or key in leaders
                    or key in registry.get('discharges', {}) or not officer.alive or not officer.health
                    or officer.faction_id is not None or officer.troops):
                continue
            age = _age(game, state, key)
            if age >= AGE:
                person = eligible(key, city, age, female(state, officer))
                person.update(owner=origin, recruit=reason, worth=treaty.value(officer))
                yield person
    # A former clerk lives locally, without a post or a place in the payroll.
    for key, status in sorted(state.extension['civil_staff'].get('discharges', {}).items()):
        if status != 'local' or key in occupied or key in wives:
            continue
        city = state.cities[state.extension['free_locations'][key]]
        officer = state.officers[key]
        if city.owner != state.player or not officer.alive or not officer.health:
            continue
        age, woman = _age(game, state, key), female(state, officer)
        if age >= MIN_AGE[woman]:
            yield dict(eligible(key, city, age, woman), discharged=True)
    for records in (pool['children'], pool.get('matches', {})):
        for key, record in records.items():
            if key in state.officers or key in occupied or key in wives:
                continue
            age = _age(game, state, key)
            if age < min(MIN_AGE) or record.get('retired'):
                continue
            city = _residence(state, pool['couples'][record['pair']], homes, child=records is pool['children'])
            if city and city.owner == state.player:
                person = _pending(game, state, key)
                woman = person['gender'] == 'female'
                if age >= MIN_AGE[woman]:
                    yield eligible(key, city, age, woman, pending=person)


def _origin(game, state, key, city, locations):
    child = state.extension[FIELD]['children'].get(key)
    if child:
        return child['origin']
    match = state.extension[FIELD].get('matches', {}).get(key)
    if match:
        home = match['home']
        return {art.region(home, staff._culture(game, home)):1024}
    record = state.extension['civil_staff']['people'].get(key, {})
    home = record.get('origin') or locations.get(state.officers[key].person_id) or city
    return {art.region(home, staff._culture(game, home)):1024}


def _rates(age):
    return next((band for band in reversed(RATES) if age >= band[0]), (0, 0, 0))


def conception_rate(age):
    return _rates(age)[1]


def loss_rate(age):
    return _rates(age)[2]


def _phase(state):
    return (state.day - 1) // 10


def _deadline(row):
    # Old saves recorded the due month alone. Recover the conception month
    # and use its first turn when the actual day was not recorded.
    due = row['due']
    if type(due) is int:
        return (due - LEGACY_MONTHS) * TURNS_PER_MONTH + INTERVAL
    return due[0] * TURNS_PER_MONTH + due[1]


def _recovery(pool, tick):
    """Rebuild once per settlement or view, across all marriages of each mother."""
    ready = {}
    for child in pool['children'].values():
        until = child['birth'] * TURNS_PER_MONTH + child.get('birth_phase', 0) + RECOVERY
        if until >= tick:
            mother = pool['couples'][child['pair']]['parents'][1]
            ready[mother] = max(ready.get(mother, 0), until)
    return ready


def _pregnancy_risk(game, state, row):
    return loss_rate(_age_at(game, state, row['parents'][1], (_deadline(row) - INTERVAL) // TURNS_PER_MONTH))


@lru_cache(maxsize=4096)
def _loss_turn(seed, father, mother, conceived):
    # Independent timing, reproducible across reloads without saving a future
    # outcome. Only immutable pregnancy identifiers enter this bounded cache.
    draw = staff._seed(f'pregnancy-window:{seed}:{father}:{mother}:{conceived}')
    return FIRST_LOSS_TURN + bisect_right(LOSS_CUMULATIVE, draw % LOSS_CUMULATIVE[-1])


def _miscarried(game, state, row):
    # A separate deterministic draw per pregnancy, even after a load. Never
    # sample per fetus or consume the shared campaign RNG.
    a, b = row['parents']
    start = (_deadline(row) - INTERVAL) // TURNS_PER_MONTH
    return staff._seed(f'pregnancy-loss:{state.seed}:{a}:{b}:{start}') % 10000 < _pregnancy_risk(game, state, row)


def _current_rate(game, state, row, now):
    a, b = row['parents']
    if not _active(state, row) or _age_at(game, state, a, now) < MIN_AGE[0]:
        return 0
    return officer_bonds.fertility(state, row, conception_rate(_age_at(game, state, b, now)))


def _conceive(game, state, row, now):
    a, b = row['parents']
    rate = _current_rate(game,state,row,now)
    if rate and staff._seed(f'family:{state.seed}:{a}:{b}:{now}') % 1000 < rate:
        row['due'] = list(divmod(now * TURNS_PER_MONTH + _phase(state) + INTERVAL, TURNS_PER_MONTH))


def _locations(game):
    locations = dict(game.catalog.data.get('appearance_locations', {}))
    locations.update((p['person_id'],p['city']) for p in game.catalog.data['initial_officers'])
    return locations


def _couple(game, state, first, second, kind, secondary=False, *, locations=None):
    check(_compatible(first, second))
    father, mother = (second, first) if first['female'] else (first, second)
    parents = [father['key'], mother['key']]
    pool = state.extension[FIELD]
    if locations is None:
        locations = _locations(game)
    pool['couples'].append(dict(parents=parents, start=staff.month_index(state), kind=kind,
        owner=first['owner'], home=first['city'], secondary=secondary,
        origin=art.merge(*(_origin(game, state, row['key'], row['city'], locations) for row in (father,mother)))))
    # A pending birth stays with the original parents even after remarriage.
    row = pool['couples'][-1]
    if kind in ('treaty','history') and second['owner'] != first['owner']:
        row['partner'] = second['owner']
    for member in (first, second):
        if member.get('uncommissioned'):
            state.extension[women_debut.FIELD][str(member['key'])]['owner'] = member['owner']
    officer_bonds.wedding(game,state,row)
    tick = staff._tick(state)
    if (not any(other['parents'][1] == parents[1] and 'due' in other for other in pool['couples'])
            and _recovery(pool, tick).get(parents[1], 0) <= tick):
        _conceive(game, state, row, row['start'])
    if state.player in (first['owner'], second['owner']):
        game._note(state, ' · '.join(_name(game,state,i) for i in parents) + ('　納妾' if secondary else '　婚姻'))


def historical(game, state, a, b, home, source):
    if FIELD not in state.extension:
        return True
    busy = _busy(state)
    if a in busy or b in busy:
        return False
    owner = state.cities[home].owner
    if state.cities[source].owner in treaty.partners(state, owner,
            (row for row in state.extension[FIELD]['couples'] if _active(state, row)), _household_index(state)[1]):
        return False
    pair = [_candidate(game, state, key, state.cities[city], _age(game, state, key),
                       _female(game, state, key)) for key, city in ((a,home),(b,source))]
    if not _compatible(*pair):
        return False
    if any(p['age'] < AGE for p in pair):
        return False
    _couple(game,state,*pair,'history')
    return True


def _enlist(game, state, city, person):
    m = staff.month_index(state)
    key = person['id']
    person.update(health=person['profile']['health_max'], troops=0, experience=0, offered_month=m,
                  expires_month=m+staff.RULES['candidate_months'], city=city.id, owner=city.owner,
                  hired_month=m, paid_month=m, unpaid_months=0, working=True, action_turn=0)
    state.extension['civil_staff']['people'][key] = person
    definition = staff.definition(person)
    if state.extension.get('lifespan') == 'none' and definition.death_year < state.year:
        definition = replace(definition, death_year=400)
    state.officers[key] = initialize_officer(definition, key, staff.officer_profile(person),
        year=state.year, faction_id=city.owner, loyalty=80, rules=game.catalog.rules, resolve_death_year=True)
    city.roster.officer_ids.append(key)
    # The AI may purchase armor before the command's closing synchronization.
    if 'equipment' in state.extension:
        from . import equipment
        equipment.register(game, state, state.officers[key])


def _match_age(seed, woman):
    # Generation never changes a recorded birthday or advances either RNG.
    return women_debut.DEBUT + staff._seed(f'match-age:{seed}') % 3 if woman else AGE


@lru_cache(maxsize=512)
def _local_surnames(schema, culture, woman):
    """Only immutable roster data is shared. Different save schemas use different slots."""
    local = art.local_staff
    if schema == staff.SCHEMA:
        slots = (3, 4) if woman else (0, 1, 2)
        names = (local.LEGACY_NAMES[culture][slot] for slot in slots)
    else:
        weights = local.WEIGHTS if schema == staff.REGIONAL_SCHEMA else local.PREVIOUS_WEIGHTS
        slots = local.SLOTS['female' if woman else 'male']
        names = (local.NAMES[culture][slot - 1]
                 for slot, (_, weight) in zip(slots, weights[culture][woman]) if weight)
    return frozenset(_surname(name).translate(_VARIANTS) for name in names)


def _seek_offer(game, state, home, first):
    """Resolve the draw before spending a book. Single-surname towns can have no match."""
    staff_pool = state.extension['civil_staff']
    woman = not first['female']
    schema = staff_pool['schema']
    culture = staff._culture(game, home.id, original=schema == staff.SCHEMA)
    if culture and not (_local_surnames(schema, culture, woman) - {first['surname']}):
        return None
    for number in range(staff_pool['next_id'], 1000001):
        person = recruit(game, state, number, home.id, 100 if woman else 0)
        if _surname(person['name']).translate(_VARIANTS) != first['surname']:
            return number, person
    return None


def _seek(game, state, home, first, offer=None):
    staff_pool = state.extension['civil_staff']
    pool = state.extension[FIELD]
    woman = not first['female']
    offer = offer or _seek_offer(game, state, home, first)
    check(offer is not None)
    number, person = offer
    key = person['id']
    staff.complete_profile(state, number, person)
    age = _match_age(f'{state.seed}:{key}', woman)
    birth = staff.month_index(state) - 12 * age
    if age >= AGE and game._city_occupancy(state, home) < game.catalog.rules.city_officer_capacity:
        _enlist(game, state, home, dict(person, life_version=2, match_birth=birth, match_start=staff.month_index(state)))
    staff_pool['next_id'] = number + 1
    pool.setdefault('matches', {})[key] = dict(pair=len(pool['couples']), home=home.id,
                                               female=woman, birth=birth, start=staff.month_index(state))
    return _candidate(game, state, key, home, age, woman, pending=person)


# Each action uses one ordinary strategy book. Parent and pair IDs never change.
CHANGE_COSTS = dict(separate=50, repudiate=100, dismiss=30, promote=50, break_treaty=0)
PERSONAL_LOSS = 20
DIPLOMATIC_LOSS = 10


def _household_index(state):
    """One location and primary-wife snapshot for a view or a single order."""
    pool = state.extension[FIELD]
    homes = _homes(state)
    locations = {
        key: city
        for city in state.cities.values()
        for key in city.roster.officer_ids
        if state.officers[key].faction_id == city.owner
    }
    for ref, posting in state.extension.get(women_debut.FIELD, {}).items():
        locations[int(ref)] = women_debut.residence(state, posting, homes)
    # A march or a posting may temporarily remove an officer from the city roster.
    for row in pool['couples']:
        for key in row['parents']:
            if key not in locations and (officer := state.officers.get(key)):
                locations[key] = homes.get(officer.faction_id)
    for key, status in state.extension['civil_staff'].get('discharges', {}).items():
        if status == 'local':
            locations[key] = state.cities[state.extension['free_locations'][key]]
    for group in (pool['children'], pool.get('matches', {})):
        for key, person in group.items():
            if key not in state.officers and not person.get('retired'):
                union = pool['couples'][person['pair']]
                locations[key] = _residence(state, union, homes, child=group is pool['children'])
    wives = {u['parents'][0] for u in pool['couples'] if not u.get('secondary') and _active(state, u)}
    return homes, locations, wives


def _changes(state, row, index, *, owner=None):
    """The server supplies the same offers for the family panel and final check."""
    owner = state.player if owner is None else owner
    if not _active(state, row):
        return {}
    homes, locations, wives = index
    a, b = row['parents']
    father, mother = locations.get(a), locations.get(b)
    courts = {c.owner for c in (father, mother) if c and c.owner in homes and c.owner != 'neutral'}
    foreign = row.get('partner')
    if owner not in courts and not (foreign and owner in (row['owner'], foreign) and owner in homes):
        return {}
    # The only historical wedding in legacy campaigns is the Sun–Liu transfer.
    if not foreign and row['kind'] == 'history' and row['owner'] == 'shu' and 'wu' in homes:
        foreign = 'wu'
    treaty = row['kind'] == 'treaty' or foreign is not None or len(courts) > 1
    secondary = row.get('secondary', False)
    offers = {}
    if treaty:
        # Use the original signatories when known, including after a wedding transfer.
        other = None
        if owner in (row['owner'], foreign):
            original = foreign if owner == row['owner'] else row['owner']
            if original in homes:
                other = original
        if not other:
            other = next((k for k in courts if k != owner), None)
        loss = min(DIPLOMATIC_LOSS, diplomacy.relation(state, owner, other)) if other else 0
        offers['break_treaty'] = dict(other=other, loss=loss)
    elif secondary:
        if father and father.owner == owner:
            offers['dismiss'] = {}
    else:
        offers['separate'] = {}
        if father and father.owner == owner:
            offers['repudiate'] = dict(loss=PERSONAL_LOSS)
    if secondary and a not in wives and father and father.owner == owner:
        offers['promote'] = {}
    if officer_bonds.graph(state):
        for op,info in offers.items():
            if op=='repudiate':
                info.pop('loss')
            info['bond']=officer_bonds.family_delta(state,op)
    return {op: dict(info, gold=CHANGE_COSTS[op]) for op, info in offers.items()}


def _change(state, home, data, *, ai_index=None):
    check_keys(data, 'pair', 'op')
    check(FIELD in state.extension)
    rows = state.extension[FIELD]['couples']
    i, op = data['pair'], data['op']
    check(staff._int(i, 0, len(rows) - 1) and type(op) is str)
    row = rows[i]
    index = ai_index if ai_index is not None else _household_index(state)
    offer = _changes(state, row, index, owner=home.owner if ai_index is not None else None).get(op)
    check(offer and home.gold >= offer['gold'])
    command_books.spend(state, home, 'strategy')
    home.gold -= offer['gold']
    now = staff.month_index(state)
    if 'bond' in offer:
        officer_bonds.change(state,*row['parents'],offer['bond'],op)
    if op == 'promote':
        row.update(secondary=False, promoted=now)
        return
    homes, locations, _ = index
    father = locations.get(row['parents'][0])
    if father is None or father.owner == 'neutral':
        father = _residence(state, row, homes) or home
    row['ended'] = dict(month=now, reason=op, owner=father.owner, home=father.id)
    if op == 'break_treaty' and offer['other']:
        diplomacy._change_relation(state, home.owner, offer['other'], -offer['loss'])


def order(game, state, home, data):
    if data['action'] == 'family_change':
        return _change(state,home,data)
    if data['action'] == 'family_enable':
        check_keys(data)
        configure(game,state)
        return
    check_keys(data,'first','second', *(k for k in ('secondary', 'offer') if k in data))
    secondary = data.get('secondary', False)
    check(FIELD in state.extension and type(secondary) is bool and type(data['first']) in (int,str)
          and (data['second'] is None or type(data['second']) in (int,str)))
    away = game._march_ids(state)
    hostile = diplomacy.active_conflicts(state)[1] if 'offer' in data else None
    choices = {p['key']:p for p in _candidates(game,state,away=away,local='offer' not in data,hostile=hostile)}
    a = choices.get(data['first'])
    check(a and not a.get('pool_only') and a['owner'] == home.owner and a['city'] == home.id)
    b = choices.get(data['second'])
    check(data['second'] is None or (b and _compatible(a,b)))
    foreign = b is not None and a['owner'] != b['owner']
    check(('offer' in data) == foreign)
    if foreign:
        check(a.get('dynasty'))
        charge = wedding_charge(state, home, COSTS['treaty'])
        # Either side can be the reigning husband. Never turn a primary offer
        # into a secondary marriage when his household has changed.
        husband = b if a['female'] else a
        check(secondary == husband['wife'])
        if secondary:
            check(husband.get('ruler') and husband['used'] < husband['limit'])
        terms = treaty.quote(game, state, choices.values(), away, COSTS['treaty'], hostile)
        result = treaty.negotiate(state, a, b, terms, data['offer'])
        command_books.spend(state, home, 'strategy')
        if result is None:
            game._note(state, f'聯姻交涉遭拒 · {a["name"]} · {b["name"]} · 聘禮未交割')
            return
        prices.wedding_debit(state, home, charge)
        # Children reside with the receiving court. Keep both original signatories.
        pair = (b, a) if data['offer']['direction'] == 'send' else (a, b)
        _couple(game, state, *pair, 'internal' if b.get('recruit') else 'treaty', secondary)
        state.extension[FIELD]['couples'][-1]['agreement'] = data['offer']['direction']
        treaty.settle(game, state, a, b, data['offer'], result)
        return
    check(a['wife'] == secondary and (not b or not b['wife']))
    if secondary:
        check(not a['female'] and a['used'] < a['limit'])
    _marry(game, state, home, a, b, secondary)


COSTS = dict(internal=40, seek=120, treaty=100)


def wedding_charge(state, home, fee, *, use_grain=False):
    if not use_grain and home.gold >= fee:
        return 'gold', fee
    from . import transport_capacity
    amount = prices.wedding_grain(fee)
    check(transport_capacity.current_grain(state, home) >= amount)
    return 'grain', amount


def _marry(game, state, home, a, b, secondary, *, locations=None, use_grain=False):
    check(not a.get('pool_only'))
    if b and b.get('pool_only'):
        check(b['owner']==a['owner'] and _compatible(a,b))
    check(b is None or a['owner'] == b['owner'])
    kind = 'seek' if b is None else 'internal'
    cost = COSTS[kind]
    charge = wedding_charge(state, home, cost, use_grain=use_grain)
    if kind == 'seek':
        offer = _seek_offer(game, state, home, a)
        if offer is None:
            if locations is not None:  # The automatic monthly review can skip this order.
                return
            from .errors import GameError
            raise GameError('本地無異姓人選，請改用配婚。')
    command_books.spend(state, home,'strategy')
    if kind == 'seek':
        b = _seek(game, state, home, a, offer)
    elif b.get('pool_only'):
        clerk_pool.spouse(game, state, home, b)
    _couple(game,state,a,b,kind,secondary,locations=locations)
    prices.wedding_debit(state, home, charge)


def abilities(seed, pair):
    result = {}
    for field, x, y in zip(STATS, *pair):
        hi, lo = max(x,y), min(x,y)
        draw = staff._seed(f'{seed}:talent:{field}')
        # High aptitude is likely but not guaranteed. Each attribute has its own roll.
        strong = hi >= 85 and draw % 100 < (95 if lo >= 85 else 80)
        base = (4*hi+lo+2)//5 if strong else (hi+lo+1)//2
        value = base + (draw//100 % 17) - 8
        result[field] = min(100, max(80 if strong else 1, value))
    return result


def _child_seed(state, key, father, mother, birth):
    return f'{state.seed}:{key}:{father}:{mother}:{birth}'


def pending_cards(game, state):
    """Only the genealogy query needs relatives without an officer slot."""
    pool = state.extension.get(FIELD, {})
    children = pool.get('children', {})
    matches = pool.get('matches', {})
    cards = {}

    def lookup(key):
        if key not in cards:
            child = key in children
            entry = (children if child else matches)[key]
            person = (_child_record(game, state, key, relatives=lookup) if child
                      else _match_record(game, state, key))
            cards[key] = dict(name=person['name'], portrait=person['portrait'],
                              age=_age(game, state, key), gender=person['gender'],
                              alive=not entry.get('retired'),
                              stats=[person['profile'].get(k) for k in STATS])
        return cards[key]

    for records in (matches, children):
        for key in records:
            if key not in state.officers:
                lookup(key)
    return cards


def _child_record(game, state, key, *, relatives=None):
    pool = state.extension[FIELD]
    child = pool['children'][key]
    father,mother = pool['couples'][child['pair']]['parents']
    seed = _child_seed(state,key,father,mother,child['birth'])
    roll = staff._seed(seed)
    gender = 'female' if roll % 2 else 'male'
    surname = _surname(relatives(father)['name'] if relatives and father not in state.officers
                       else _name(game, state, father))
    order = child.get('order', 0)
    naming = staff._seed(f"names:{state.seed}:{father}:{mother}:{child['birth']}") if order else roll
    name = child_name(surname, gender, naming, order)
    faces = {(state.extension['civil_staff']['people'].get(p, {}) if p in state.officers
              else relatives(p) if relatives else _pending(game, state, p)).get('portrait') for p in (father, mother)}
    edition = child.get('art_version', 1)
    face_roll = roll // 131
    if edition >= 3 or (edition == 2 and len(child['origin']) == 2):
        # Same starting offset within the family, then rotate by sibling.
        face_roll = staff._seed(f'kin:{state.seed}:{father}:{mother}')
    home = pool['couples'][child['pair']]['home']
    portrait = art.descendant(child['origin'], gender, face_roll, faces, child['sibling'],
                              edition=edition, culture=staff._culture(game, home))
    profile = abilities(seed,child['stats'])
    profile['health_max'] = 65 + roll//29 % 26
    return dict(id=key, name=name, gender=gender, portrait=portrait, profile=profile,
                specialty=staff.SPECIALTIES[roll//101 % 3], birth_month=child['birth'])


def _stats(p):
    return [battle_command.rating(p), p.profile.martial_strength, p.profile.intellect,
            p.profile.politics, p.profile.virtue]


def _parent_stats(game, state, key):
    if key in state.officers:
        return _stats(state.officers[key])
    profile = _pending(game, state, key)['profile']
    return [profile.get(k, 50) for k in STATS]


def _commission(game, state, pool, now):
    # Capacity is local to this pass. One occupancy scan, decrement on every enlistment.
    waiting = []
    for group in (pool['children'], pool.get('matches', {})):
        for key, row in group.items():
            age = (now - row['birth']) // 12
            if age < AGE or key in state.officers or row.get('retired'):
                continue
            # A full realm must not grant immortality or re-roll a spouse's lifetime.
            if age >= 60 and state.extension.get('lifespan') != 'none':
                person = _pending(game, state, key)
                if staff.death_year(dict(person, offered_month=now)) < state.year:
                    row['retired'] = True
                    continue
            waiting.append((row['birth'], key, row['pair']))
    if not waiting:
        return
    homes = _homes(state)
    slots, cities = {}, defaultdict(list)
    for city in sorted(state.cities.values(), key=lambda c: c.id, reverse=True):
        slots[city.id] = game.catalog.rules.city_officer_capacity - game._city_occupancy(state, city)
        if city.owner != 'neutral' and slots[city.id] > 0:
            cities[city.owner].append(city)
    for _, key, pair in sorted(waiting):
        home = _residence(state, pool['couples'][pair], homes, child=key in pool['children'])
        if not home:
            continue
        seats = cities[home.owner]
        while seats and not slots[seats[-1].id]:
            seats.pop()
        if seats:
            city = home if slots[home.id] > 0 else seats[-1]
            person = _pending(game, state, key)
            _enlist(game, state, city, person)
            slots[city.id] -= 1
            if city.owner == state.player:
                game._note(state, person['name']+'　入仕 · '+game.catalog.map_cities[city.id]['name'])
    # Enlistment can fill a post, but it cannot change the owner of a city.
    return homes


def birth_count(seed, father, mother, month):
    """One independent 1/89 continuation chance for each additional child."""
    size = 1
    while True:
        roll = staff._seed(f'multiple:{seed}:{father}:{mother}:{month}:{size}')
        if not roll or roll % MULTIPLE_DENOMINATOR:
            return size
        size += 1


def _credit_consort(state, couple):
    """A pending resident has no loyalty until commissioned. Credit exactly once."""
    key = couple['parents'][1]
    mother = state.officers.get(key)
    if not _alive(state, key):
        del couple['loyalty_due']
    elif mother and mother.faction_id:
        mother.loyalty = min(100, mother.loyalty + couple.pop('loyalty_due'))


def _deliver(game, state, index, couple, now, siblings, *, homes=None):
    a, b = couple['parents']
    size = birth_count(state.seed, a, b, now)
    people = state.extension['civil_staff']
    if people['next_id'] + size - 1 > 1000000:
        return
    children = state.extension[FIELD]['children']
    stats = [_parent_stats(game, state, k) for k in (a,b)]
    residence = _residence(state, couple, _homes(state) if homes is None else homes)
    own = (residence is not None and residence.owner == state.player) or any(
        officer and officer.alive and officer.faction_id == state.player
        for officer in (state.officers.get(a), state.officers.get(b)))
    names, newborns = [], []
    for order in range(1, size+1):
        key = f"clerk-{people['next_id']:06d}"
        people['next_id'] += 1
        gender = staff._seed(_child_seed(state,key,a,b,now)) % 2
        children[key] = dict(pair=index, birth=now, birth_phase=_phase(state), art_version=art.EDITION,
                             sibling=siblings[index,gender], origin=couple['origin'].copy(),
                             stats=[values.copy() for values in stats])
        newborns.append(key)
        if size > 1:
            children[key].update(multiple=size, order=order)
        siblings[index,gender] += 1
        if own:
            names.append(_child_record(game, state, key)['name'])
    officer_bonds.change(state, a, b, BIRTH_AFFINITY * size, 'birth')
    father = state.officers.get(a)
    if (father and state.extension['leaders'].get(father.faction_id) == a and _active(state, couple)):
        couple['loyalty_due'] = min(100, couple.get('loyalty_due', 0) + CONSORT_LOYALTY * size)
        _credit_consort(state, couple)
    if names:
        # Pending spouses and newborns may have no officer ID. Keep the names
        # at delivery so the receipt survives later postings and enlistment.
        father_name, mother_name = _name(game, state, a), _name(game, state, b)
        label = '誕生' if size == 1 else f'{size}胞胎'
        game._note(state, f'{father_name} · {mother_name}　{label}　' + '、'.join(names))
        game._emit_event(state, 'child_birth', factions=[state.player],
                         details=dict(father=father_name, mother=mother_name, children=names))
    return newborns


def settle(game, state):
    if FIELD not in state.extension:
        return
    pool = state.extension[FIELD]
    now = staff.month_index(state)
    phase = _phase(state)
    tick = now * TURNS_PER_MONTH + phase
    monthly = pool['month'] < now
    if not monthly and pool.get('phase', 0) >= phase:
        return
    pool.update(month=now, phase=phase)
    if monthly:
        officer_bonds.settle(game,state)
    if not pool['couples']:
        if monthly and officer_bonds.graph(state):
            officer_bonds.register_kin(state)
        return
    homes = _commission(game, state, pool, now) if monthly else None
    children = pool['children']
    expecting, deliveries = set(), []
    for i, couple in enumerate(pool['couples']):
        if monthly and 'loyalty_due' in couple:
            _credit_consort(state, couple)
        if 'due' not in couple:
            continue
        mother = couple['parents'][1]
        expecting.add(mother)
        deadline = _deadline(couple)
        conceived = deadline - INTERVAL
        elapsed = tick - conceived
        if not _alive(state, mother):
            del couple['due']
        elif deadline <= tick:
            del couple['due']
            deliveries.append((i,couple))
        elif (FIRST_LOSS_TURN <= elapsed <= LAST_LOSS_TURN
              and elapsed == _loss_turn(state.seed, *couple['parents'], conceived)
              and _miscarried(game, state, couple)):
            del couple['due']
            if state.player in (couple['owner'], couple.get('partner'), couple.get('ended', {}).get('owner')):
                game._note(state, _name(game, state, mother) + '　流產')
    newborns = []
    if deliveries:
        if homes is None:
            homes = _homes(state)
        siblings = Counter()
        for key, child in children.items():
            i = child['pair']
            a,b = pool['couples'][i]['parents']
            siblings[i,staff._seed(_child_seed(state,key,a,b,child['birth'])) % 2] += 1
        for i, couple in deliveries:
            newborns.extend(_deliver(game, state, i, couple, now, siblings, homes=homes) or ())

    if (monthly or newborns) and officer_bonds.graph(state):
        officer_bonds.register_kin(state, newborns=newborns)

    # A mid-month recovery replaces the skipped start-of-month attempt.
    # No extra monthly rolls or city scans on ordinary intermediate turns.
    ready = _recovery(pool, tick)
    if not monthly and tick not in ready.values():
        return
    active = {c.owner for c in state.cities.values()}
    for couple in pool['couples']:
        mother = couple['parents'][1]
        until = ready.get(mother, 0)
        if (mother in expecting or couple['owner'] not in active or not _active(state, couple)):
            continue
        if tick == until or (monthly and tick > until and couple['start'] < now):
            _conceive(game, state, couple, now)


def view(game, state):
    pool = state.extension[FIELD]
    tick = staff._tick(state)
    ready = _recovery(pool, tick)
    families = []
    visible, members = {}, {}
    registry = _household_index(state)
    expecting = {r['parents'][1] for r in pool['couples'] if 'due' in r}
    homes, locations, _ = registry
    previous, births = {}, Counter()
    # Read-only records precede live unions. A subsequent divorce or loss
    # supersedes the previous status without erasing the original marriage.
    for record in marriage_register.opening_widows(game.catalog, state):
        husband, wife = record['parents']
        previous[wife] = 'widowed'
        if state.player not in ('wu', state.officers[wife].faction_id):
            continue
        members[husband] = dict(name=game.catalog.name(husband), serving=False, alive=False)
        members[wife] = dict(name=_name(game, state, wife), age=_age(game, state, wife),
                             serving=_alive(state, wife), alive=_alive(state, wife))
        families.append(dict(record, pair=f'prior-{wife}', opening=True, widowed=True,
                             changes={}, children=[]))
    for index,row in enumerate(pool['couples']):
        mother = row['parents'][1]
        if 'ended' in row or not _alive(state, row['parents'][0]):
            previous[mother] = 'divorced' if 'ended' in row else 'widowed'
        residence = _residence(state,row,homes)
        if (state.player not in (row['owner'],row.get('partner'),residence.owner if residence else None)
                and not any(locations.get(k) and locations[k].owner == state.player for k in row['parents'])):
            continue
        for key in row['parents']:
            if key not in members:
                members[key] = dict(name=_name(game,state,key), age=_age(game,state,key),
                                    serving=key in state.officers and str(key) not in state.extension.get(women_debut.FIELD, {}),
                                    alive=_alive(state,key))
                if key in pool.get('matches', {}):
                    members[key]['stats'] = _parent_stats(game, state, key)
                if key in state.extension['civil_staff'].get('discharges', {}):
                    members[key].update(serving=False, discharged=True)
        entry = dict(row, pair=index, children=[], changes=_changes(state,row,registry),
                     widowed='ended' not in row and not _active(state,row))
        if row.get('opening'):
            ids = tuple(state.officers[k].person_id for k in row['parents'])
            entry['opening_date'] = marriage_register.BY_PAIR[ids].start
        if 'due' in row:
            deadline = _deadline(row)
            entry['due'], entry['due_phase'] = divmod(deadline, TURNS_PER_MONTH)
            if tick < deadline - INTERVAL + LAST_LOSS_TURN:
                entry['loss_rate'] = _pregnancy_risk(game, state, row)
        elif ready.get(mother, 0) > tick and _active(state, row):
            entry['recovery_until'] = divmod(ready[mother], TURNS_PER_MONTH)
        if 'ended' in row:
            entry['ended'] = dict(row['ended'])
            entry['custody'] = residence.id if residence else None
        if officer_bonds.graph(state):
            entry['affinity']=officer_bonds.score(state,*row['parents'])
            if _active(state,row) and mother not in expecting and 'recovery_until' not in entry:
                entry['current_rate']=_current_rate(game,state,row,pool['month'])
        families.append(entry)
        visible[index] = entry
    for key,child in pool['children'].items():
        births[pool['couples'][child['pair']]['parents'][1]] += 1
        if child['pair'] not in visible:
            continue
        person = _child_record(game,state,key)
        visible[child['pair']]['children'].append(dict(
            key=key, name=person['name'], female=person['gender']=='female',
            portrait=person['portrait'], stats=[person['profile'][k] for k in STATS],
            origin=child['origin'], birth=child['birth'], age=_age(game,state,key),
            multiple=child.get('multiple',1), order=child.get('order',1),
            serving=key in state.officers, alive=_alive(state,key)))
    social={}
    away=game._march_ids(state)
    if officer_bonds.graph(state):
        social['marriage_bond'] = MARRIAGE_BOND
        social['social']=officer_bonds.view(game,state,locations,away,previous=previous)
    hostile = diplomacy.active_conflicts(state)[1]
    candidates = list(_candidates(game, state, homes=homes, away=away, locations=locations,
                                  hostile=hostile, members=members))
    for p in candidates:
        if p['key'] in previous:
            p.update(previous=previous[p['key']], children=births[p['key']])
    # Display only. Child and action references always address the original pair index.
    families.sort(key=lambda row: row.get('opening_date', float('inf')))
    from . import family_ai
    terms = treaty.quote(game, state, candidates, away, COSTS['treaty'], hostile)
    proposals = family_ai.clerk_orders(game, state, candidates=candidates, stock=terms['land'])
    return dict(**social, candidates=candidates, families=families, members=members,
                negotiation=terms, proposals=proposals,
                rate=female_rate(state), rates=list(RATES), interval=INTERVAL, recovery=RECOVERY,
                loss_weights=list(LOSS_WEIGHTS), first_loss_turn=FIRST_LOSS_TURN,
                multiple_denominator=MULTIPLE_DENOMINATOR, birth_affinity=BIRTH_AFFINITY,
                consort_loyalty=CONSORT_LOYALTY)


def validate(game, state):
    pool = state.extension[FIELD]
    now = staff.month_index(state)
    staff_pool = state.extension['civil_staff']

    def valid(condition):
        if not condition:
            raise ValueError('Family register')

    def valid_key(key):
        valid(isinstance(key,str) and staff._ID.fullmatch(key) and
              key == f"clerk-{int(key[6:]):06d}" and 1 <= int(key[6:]) < staff_pool['next_id'])

    valid(isinstance(pool,dict) and set(pool)-{'matches','social','opening_version','phase','consort_legacy'}=={'version','month','couples','children'}
          and type(pool['version']) is int and pool['version'] in (1,2)
          and type(pool['month']) is int and pool['month']==now
          and ('phase' not in pool or (staff._int(pool['phase'],0,2) and pool['phase']==_phase(state)))
          and isinstance(pool['couples'],list) and isinstance(pool['children'],dict)
          and isinstance(pool.get('matches', {}), dict))
    if 'opening_version' in pool:
        valid(pool['version'] == 2 and type(pool['opening_version']) is int
              and pool['opening_version'] == marriage_register.VERSION)
    if 'consort_legacy' in pool:
        legacy = pool['consort_legacy']
        valid(isinstance(legacy, dict) and len(legacy) <= len(state.officers))
        for person, amount in legacy.items():
            officer = state.officers.get(game.catalog.ids.get(person, person))
            valid(officer is not None and officer.person_id == person and not officer.alive
                  and not female(state, officer) and staff._int(amount, 1, consort_limits.ROYAL))
    if 'social' in pool:
        officer_bonds.validate(state)
    matches = pool.get('matches', {})
    dependents = matches.keys() | pool['children'].keys()
    valid(not matches.keys() & pool['children'].keys())
    valid(not any(t['candidate'] and t['candidate']['id'] in dependents for t in staff_pool['cities'].values()))
    valid(not any(e['person']['id'] in dependents for shelf in staff_pool.get(clerk_pool.FIELD,{}).values()
                  for entries in shelf.values() for e in entries))
    initial = set()
    for row in pool['couples']:
        valid(isinstance(row,dict) and set(row)-{'opening','secondary','due','partner','ended','promoted','agreement','loyalty_due'}=={'parents','owner','home','kind','start','origin'}
              and type(row.get('secondary', False)) is bool and ('secondary' in row or pool['version']==1)
              and row['home'] in state.cities
              and (row['owner'] in game.catalog.factions or row.get('opening') and row['owner'] == 'neutral')
              and row['kind'] in ('internal','seek','treaty','history')
              and staff._int(row['start'],0,now) and isinstance(row['parents'],list)
              and len(row['parents'])==2 and isinstance(row['origin'],dict)
              and all(type(k) in (int,str) and (k in state.officers or k in dependents) for k in row['parents'])
              and all(k in art.REGIONS and staff._int(v,1,1024) for k,v in row['origin'].items())
              and sum(row['origin'].values())==1024)
        if 'opening' in row:
            valid('opening_version' in pool and row['opening'] is True and row['kind'] == 'internal'
                  and 'agreement' not in row and 'secondary' in row
                  and all(type(k) is int and k in state.officers for k in row['parents']))
            ids = tuple(state.officers[k].person_id for k in row['parents'])
            entry = marriage_register.BY_PAIR.get(ids)
            year, month = game.catalog.data['start_year'], game.catalog.data['start_month']
            date = year * 100 + month
            valid(entry and entry.active(date) and ids not in initial and row['start'] == year * 12 + month - 1
                  and entry.secondary(date) == (row['secondary'] or 'promoted' in row))
            initial.add(ids)
        if 'agreement' in row:
            valid('secondary' in row and (
                (row['kind'] == 'internal' and row['agreement'] == 'recruit') or
                (row['kind'] == 'treaty' and 'partner' in row and row['agreement'] in ('receive','send','alliance'))))
        if 'partner' in row:
            valid(row['kind'] in ('treaty','history') and row['partner'] in game.catalog.factions
                  and row['partner'] != row['owner'])
        if 'promoted' in row:
            valid(row.get('secondary') is False and row['kind'] != 'history'
                  and staff._int(row['promoted'],row['start'],now))
        if 'ended' in row:
            end = row['ended']
            valid(type(end) is dict and set(end)=={'month','reason','owner','home'}
                  and staff._int(end['month'],row.get('promoted',row['start']),now)
                  and end['owner'] in game.catalog.factions and end['home'] in state.cities
                  and end['reason'] in (('dismiss','break_treaty') if row.get('secondary')
                                        else ('separate','repudiate','break_treaty'))
                  and (row['kind'] != 'treaty' and 'partner' not in row or end['reason']=='break_treaty'))
    for key in dependents:
        record = pool['children'].get(key) or matches.get(key)
        valid(isinstance(record, dict))
        if 'retired' in record:
            valid(record['retired'] is True and key not in state.officers
                  and staff._int(record['birth'], 0, now - 60*12))
    for key, record in matches.items():
        valid_key(key)
        valid(isinstance(record,dict) and set(record)-{'retired'}=={'pair','home','birth','female','start'}
              and type(record['female']) is bool and staff._int(record['pair'],0,len(pool['couples'])-1)
              and staff._int(record['birth'],0,now))
        row = pool['couples'][record['pair']]
        valid(row['kind']=='seek' and row['home']==record['home'] and record['start']==row['start']
              and staff._int(record['start'], record['birth'], now)
              and (record['start']-record['birth'])//12 <= 104
              and row['parents'][int(record['female'])]==key)
        if key in state.officers:
            person = staff_pool['people'][key]
            valid(person.get('match_birth')==record['birth'] and person.get('match_start')==row['start']
                  and person['origin']==record['home']
                  and person['hired_month']-record['birth'] >= AGE*12
                  and person['female_rate']==(100 if record['female'] else 0))
    latest, siblings, batches = {}, Counter(), {}
    legacy_birth = set()
    tick = now * TURNS_PER_MONTH + _phase(state)
    delivered = Counter()
    for key,child in sorted(pool['children'].items(),key=lambda r:(len(r[0]),r[0])):
        valid_key(key)
        valid(isinstance(child,dict) and set(child)-{'art_version','retired','multiple','order','birth_phase'}=={'pair','birth','origin','stats','sibling'}
              and ('art_version' not in child or staff._int(child['art_version'],2,art.EDITION))
              and staff._int(child['pair'],0,len(pool['couples'])-1)
              and staff._int(child['birth'],0,now))
        i = child['pair']
        union = pool['couples'][i]
        a,b = union['parents']
        month = child['birth']
        valid(staff._int(child.get('birth_phase', 0), 0, 2))
        born = month * TURNS_PER_MONTH + child.get('birth_phase', 0)
        valid(born <= tick)
        if 'ended' in union:
            end = union['ended']['month']
            valid(born <= end * TURNS_PER_MONTH + 2 + INTERVAL if 'birth_phase' in child
                  else month <= end + LEGACY_MONTHS)
        if 'multiple' in child or 'order' in child:
            size, order = child.get('multiple'), child.get('order')
            valid(staff._int(size,2,len(pool['children'])) and staff._int(order,1,size))
            if order == 1:
                valid((i,month) not in batches and size == birth_count(state.seed,a,b,month))
                batches[i,month] = [size,0,child['stats']]
            batch = batches.get((i,month))
            valid(batch and batch == [size,order-1,child['stats']])
            batch[1] = order
        else:
            order = 1
        if order == 1:
            prior = latest.get(b, 0)
            if 'birth_phase' in child:
                # A pregnancy in an old save may already have started in
                # the month of a pre-update birth. Never cancel that child.
                earliest = prior if b in legacy_birth else prior + RECOVERY
                valid(born - INTERVAL >= max(union['start'] * TURNS_PER_MONTH, earliest))
            else:
                valid(month - max(prior // TURNS_PER_MONTH, union['start']) >= LEGACY_MONTHS)
        else:
            valid(latest.get(b) == born)
        valid(child['origin']==union['origin']
              and isinstance(child['stats'],list) and len(child['stats'])==2
              and all(isinstance(stats,list) and len(stats)==5 and all(staff._int(n,1,100) for n in stats)
                      for stats in child['stats']))
        sex = staff._seed(_child_seed(state,key,a,b,child['birth'])) % 2
        valid(type(child['sibling']) is int and child['sibling']==siblings[i,sex])
        siblings[i,sex] += 1
        if 'birth_phase' in child:
            legacy_birth.discard(b)
        else:
            legacy_birth.add(b)
        latest[b] = born
        delivered[i] += 1
        if key in state.officers:
            person = staff_pool['people'][key]
            valid(person['hired_month']-child['birth']>=AGE*12 and person.get('birth_month')==child['birth'])
    valid(all(size == total for size, total, _ in batches.values()))
    wives, occupied, used, expecting = set(), set(), Counter(), set()
    prior_wives = {}
    for i,row in enumerate(pool['couples']):
        a,b = row['parents']
        if row.get('secondary') or 'promoted' in row:
            valid((row.get('opening') or a in prior_wives and prior_wives[a] <= row['start'])
                  and row['kind'] != 'history')
        # A promoted opening consort is a primary spouse from promotion
        # onward, even when there was no earlier recorded primary marriage.
        if not row.get('secondary'):
            since = row.get('promoted', row['start'])
            prior_wives[a] = min(since, prior_wives.get(a, since))
        for sex, k in enumerate((a,b)):
            if k in pool['children']:
                valid(pool['children'][k]['pair'] < i)
            if k in matches:
                valid(matches[k]['pair'] <= i)
            # S34 records the crown prince's marriage in 221. Only this
            # authenticated opening can predate the normal proposal threshold.
            prince = (not sex and row.get('opening') and row['start'] // 12 == 221
                      and state.officers[a].person_id == 'san14-candidate-0945'
                      and state.officers[b].person_id == 'san14-candidate-0622')
            valid(_age_at(game,state,k,row['start']) >= (14 if prince else MIN_AGE[sex]))
        valid(not _female(game,state,a) and _female(game,state,b))
        if 'loyalty_due' in row:
            amount = row['loyalty_due']
            valid(staff._int(amount, 1, min(100, CONSORT_LOYALTY * delivered[i]))
                  and amount % CONSORT_LOYALTY == 0)
        if 'due' in row:
            due = row['due']
            prior = latest.get(b, 0)
            valid(b not in expecting)
            if type(due) is int:
                valid(due <= now + LEGACY_MONTHS and _deadline(row) > tick
                      and ('ended' not in row or due <= row['ended']['month'] + LEGACY_MONTHS)
                      and due >= max(row['start'], prior // TURNS_PER_MONTH) + LEGACY_MONTHS)
            else:
                valid(isinstance(due, list) and len(due) == 2 and type(due[0]) is int and staff._int(due[1], 0, 2))
                conceived = _deadline(row) - INTERVAL
                valid(tick - INTERVAL < conceived <= tick
                      and ('ended' not in row or conceived // TURNS_PER_MONTH <= row['ended']['month'])
                      and conceived >= max(row['start'] * TURNS_PER_MONTH, prior + RECOVERY))
            expecting.add(b)
        if 'secondary' in row:
            pair = [_candidate(game,state,k,state.cities[row['home']],0,bool(sex),recorded=True,
                               pending=None if k in state.officers else _pending(game,state,k))
                    for sex,k in enumerate((a,b))]
            valid(_compatible(*pair))
        if _active(state,row):
            valid(b not in occupied)
            occupied.add(b)
            if row.get('secondary'):
                used[a] += 1
            else:
                valid(a not in wives)
                wives.add(a)
    for husband, count in used.items():
        if count > consort_limits.ROYAL:
            valid(count <= consort_limits.register_ceiling(game, state, husband))
