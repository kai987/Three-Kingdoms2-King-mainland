"""Opt-in families. No campaign or clerk RNG is consumed by a household."""
from collections import Counter, defaultdict
from functools import lru_cache

from . import (battle_command, civil_staff as staff, command_books, diplomacy,
               family_portraits as art, officer_relations, succession)
from .officers import initialize_officer
from .strategy import check, check_keys

FIELD = 'households'
AGE = 18
LIMIT = 4
STATS = ('leadership', 'martial_strength', 'intellect', 'politics', 'virtue')
# Stable portrait IDs including the three additional women in the 5.20 review.
WOMEN = frozenset(f'san14-candidate-{n:04d}' for n in (
    41,50,101,120,128,129,143,157,163,164,234,249,252,292,318,321,322,383,411,444,457,
    459,471,502,509,520,558,565,580,582,584,622,624,630,636,640,741,750,757,778,779,
    792,800,816,819,825,841,858,864,898,906,936,989)) | {'historical-goguryeo-queen-u', 'world-yamatai-chief'}
COMPOUND = ('司馬','司马','諸葛','诸葛','夏侯','公孫','公孙','太史','皇甫','淳于','鍾離',
            '钟离','毌丘','上官','慕容','宇文','拓跋','呼延','須卜','丘林','尉遲','扶余',
            '鮮于','鲜于','東方','东方','公羊','歐陽','欧阳','令狐','士孫','士孙')
GIVEN = {'male':'達昇靖寧昭儒岳堅佑和安崇顯恭弘衡允謙泰毅澄雍彥良晟朗遠策',
         'female':'月宛秀瑾蘭琴綾英妍華嘉清蓉芳惠璇雲婉珂音昭雪韻嫻瑤蓮珊玉'}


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
    state.extension[FIELD] = dict(version=1, month=staff.month_index(state), couples=[], children={})


def recruit(game, state, number, origin, rate):
    person = staff._immutable_record(game, state, number)
    gender = 'female' if staff._seed(f'gender2:{state.seed}:{number}') % 100 < rate else 'male'
    original = state.extension['civil_staff']['schema'] == staff.SCHEMA
    culture = staff._culture(game, origin, original=original)
    draw = staff._seed(f'face2:{state.seed}:{number}:{origin}')
    if culture and not original:
        name, portrait = art.local_staff.choose(culture, gender, draw)
        person.update(name=name, origin=origin, gender=gender, portrait=portrait, female_rate=rate)
        return person
    if culture:
        ids = (3,4) if gender == 'female' else (0,1,2)
        slot = ids[draw % len(ids)]
        person['name'] = art.local_staff.LEGACY_NAMES[culture][slot]
        old = f'local-{culture}-{slot+1}'
    else:
        pool = staff.PORTRAIT_POOLS[gender]
        old = pool[draw % len(pool)]
        if gender == 'female':
            person['name'] = person['name'][:2] + GIVEN[gender][draw % len(GIVEN[gender])]
    area = art.region(origin, culture)
    portrait = art.local(area, gender) if draw // 17 % 3 == 0 else old
    person.update(origin=origin, gender=gender, portrait=portrait, female_rate=rate)
    return person


def _age(game, state, key):
    child = state.extension[FIELD]['children'].get(key)
    if child:
        return (staff.month_index(state)-child['birth']) // 12
    year = game.person_definition(state, key).birth_year
    return state.year - year if year else 0


def _busy(state):
    return {k for row in state.extension[FIELD]['couples']
            if all(state.officers[i].alive for i in row['parents']) for k in row['parents']}


@lru_cache(maxsize=1)
def _kin():
    # A common ancestor disqualifies a pair. A common *child* must not:
    # otherwise historically documented parents cannot marry each other.
    ancestors, links = defaultdict(set), defaultdict(set)
    for kind, a, b in succession._family_rows():
        if kind in ('parent_child','grandparent'):
            ancestors[b].add(a)
        else:
            links[a].add(b)
    for row in officer_relations.policy()['records']:
        if row['kind'] == 'adopted':
            ancestors[row['person_id']].add(row['ruler_id'])
    # Additional exclusion groups for marriage only, never succession claims.
    for group in ((551,553,557,558,565,570,578,580,582), (521,502,509,520,526,515,516,501),
                  (147,157,161,183), (792,793,795), (989,987)):
        for i,a in enumerate(group):
            links[succession._person(a)].update(succession._person(b) for b in group[i+1:])
    for parent,children in ((630,(346,348)),(249,(437,)),(163,(945,)),(816,(526,515,516)),(459,(501,))):
        for child in children:
            ancestors[succession._person(child)].add(succession._person(parent))
    marks = defaultdict(set)
    for a, relatives in links.items():
        for b in relatives:
            marker = '|'.join(sorted((a,b)))
            marks[a].add(marker)
            marks[b].add(marker)
    return dict(ancestors), dict(marks)


def _relatives(state, key):
    pool = state.extension[FIELD]
    family = {key}
    for _ in range(3):
        for ref in tuple(family):
            if ref in pool['children']:
                family.update(pool['couples'][pool['children'][ref]['pair']]['parents'])
    people = {state.officers[i].person_id for i in family}
    ancestors, marks = _kin()
    for _ in range(3):
        people.update({p for a in people for p in ancestors.get(a, ())})
    return people | {p for a in people for p in marks.get(a, ())}


def _candidates(game, state):
    busy, away = _busy(state), game._march_ids(state)
    leaders = set(state.extension['leaders'].values())
    _, hostile = diplomacy.active_conflicts(state)
    allowed = {state.player}
    for owner in {c.owner for c in state.cities.values()} - {state.player, 'neutral'}:
        if (owner,state.player) not in hostile and (state.player,owner) not in hostile and (
                diplomacy.allied(state, state.player, owner) or
                diplomacy.effective_relation(state, state.player, owner) >= diplomacy.friendly(state)):
            allowed.add(owner)
    for city in sorted(state.cities.values(), key=lambda c: c.id):
        if city.owner not in allowed:
            continue
        for key in city.roster.officer_ids:
            if key in busy or key in away or (city.owner != state.player and key in leaders):
                continue
            officer = state.officers[key]
            if not officer.alive or not officer.health or officer.faction_id != city.owner:
                continue
            age = _age(game,state,key)
            if age >= AGE:
                yield dict(key=key, city=city.id, owner=city.owner, age=age,
                           female=female(state,officer), kin=sorted(_relatives(state,key)))


def _origin(game, state, key, city, locations):
    child = state.extension[FIELD]['children'].get(key)
    if child:
        return child['origin']
    record = state.extension['civil_staff']['people'].get(key, {})
    home = record.get('origin') or locations.get(state.officers[key].person_id) or city
    return {art.region(home, staff._culture(game, home)):1024}


def _couple(game, state, first, second, kind):
    a, b = first['key'], second['key']
    check(a != b and female(state,state.officers[a]) != female(state,state.officers[b]))
    check(not _relatives(state,a).intersection(_relatives(state,b)))
    father, mother = (second, first) if female(state,state.officers[a]) else (first, second)
    parents = [father['key'], mother['key']]
    pool = state.extension[FIELD]
    locations = dict(game.catalog.data.get('appearance_locations',{}))
    locations.update((p['person_id'],p['city']) for p in game.catalog.data['initial_officers'])
    pool['couples'].append(dict(parents=parents, start=staff.month_index(state), kind=kind,
        owner=first['owner'], home=first['city'],
        origin=art.merge(*(_origin(game, state, row['key'], row['city'], locations) for row in (father,mother)))))
    game._note(state, ' · '.join(game.person_name(state,i) for i in parents) + '　婚姻')


def historical(game, state, a, b, home, source):
    if FIELD not in state.extension:
        return True
    busy = _busy(state)
    if a in busy or b in busy or _relatives(state,a).intersection(_relatives(state,b)):
        return False
    if min(_age(game,state,k) for k in (a,b)) >= AGE:
        _couple(game,state,dict(key=a,city=home,owner='shu'),dict(key=b,city=source),'history')
    return True


def _enlist(game, state, city, person):
    m = staff.month_index(state)
    key = person['id']
    person.update(health=person['profile']['health_max'], troops=0, experience=0, offered_month=m,
                  expires_month=m+staff.RULES['candidate_months'], city=city.id, owner=city.owner,
                  hired_month=m, paid_month=m, unpaid_months=0, working=True, action_turn=0)
    state.extension['civil_staff']['people'][key] = person
    state.officers[key] = initialize_officer(staff.definition(person), key, staff.officer_profile(person),
        year=state.year, faction_id=city.owner, loyalty=80, rules=game.catalog.rules)
    city.roster.officer_ids.append(key)


def order(game, state, home, data):
    if data['action'] == 'family_enable':
        check_keys(data)
        configure(game,state)
        return
    check_keys(data,'first','second')
    check(FIELD in state.extension and type(data['first']) in (int,str)
          and (data['second'] is None or type(data['second']) in (int,str)))
    choices = {p['key']:p for p in _candidates(game,state)}
    a = choices.get(data['first'])
    check(a and a['owner'] == home.owner and a['city'] == home.id)
    b = choices.get(data['second'])
    if data['second'] is None:
        kind, cost = 'seek', 120
        staff_pool = state.extension['civil_staff']
        number = staff_pool['next_id']
        check(number <= 1000000 and game._city_occupancy(state,home) < game.catalog.rules.city_officer_capacity)
        person = recruit(game,state,number,home.id,0 if a['female'] else 100)
        staff_pool['next_id'] += 1
        _enlist(game,state,home,person)
        b = dict(key=person['id'], city=home.id, owner=home.owner)
    else:
        check(b and a['female'] != b['female'])
        kind, cost = ('internal',40) if a['owner']==b['owner'] else ('treaty',100)
    check(home.gold >= cost)
    command_books.spend(state, home,'strategy')
    _couple(game,state,a,b,kind)
    home.gold -= cost
    if kind == 'treaty':
        diplomacy._change_relation(state,a['owner'],b['owner'],5)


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


def _child_record(game, state, key):
    pool = state.extension[FIELD]
    child = pool['children'][key]
    father,mother = pool['couples'][child['pair']]['parents']
    seed = _child_seed(state,key,father,mother,child['birth'])
    roll = staff._seed(seed)
    gender = 'female' if roll % 2 else 'male'
    name = game.person_name(state,father)
    surname = next((p for p in COMPOUND if name.startswith(p)),name[0])
    given = GIVEN[gender]
    name = surname + staff._FIRST[roll//2 % len(staff._FIRST)] + given[roll//127 % len(given)]
    faces = {state.extension['civil_staff']['people'].get(p,{}).get('portrait') for p in (father,mother)}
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


def settle(game, state):
    if FIELD not in state.extension:
        return
    pool = state.extension[FIELD]
    now = staff.month_index(state)
    if pool['month'] >= now:
        return
    pool['month'] = now
    if not pool['couples']:
        return
    children = pool['children']
    counts, siblings = Counter(), Counter()
    latest = {}
    cities = defaultdict(list)
    active = set()
    for city in state.cities.values():
        active.add(city.owner)
        if city.owner != 'neutral' and game._city_occupancy(state,city) < game.catalog.rules.city_officer_capacity:
            cities[city.owner].append(city)
    for key, child in children.items():
        i = child['pair']
        counts[i] += 1
        a,b = pool['couples'][i]['parents']
        siblings[i,staff._seed(_child_seed(state,key,a,b,child['birth'])) % 2] += 1
        latest[i] = max(latest.get(i,0),child['birth'])
        if now - child['birth'] < AGE*12 or key in state.officers:
            continue
        row = pool['couples'][i]
        owner = row['owner']
        if owner not in active:
            owner = next((p.faction_id for k in row['parents'] if (p := state.officers[k]).alive
                          and p.faction_id in active and p.faction_id != 'neutral'),None)
        seats = cities.get(owner,[])
        seats[:] = [c for c in seats if game._city_occupancy(state,c) < game.catalog.rules.city_officer_capacity]
        if seats and now-child['birth'] < 60*12:
            city = min(seats,key=lambda c:(c.id != row['home'], c.id))
            person = _child_record(game,state,key)
            _enlist(game,state,city,person)
            if owner == state.player:
                game._note(state, person['name']+'　成人 · '+game.catalog.map_cities[city.id]['name'])
    for i, couple in enumerate(pool['couples']):
        a,b = couple['parents']
        if (counts[i] >= LIMIT or now - latest.get(i,couple['start']-9) < 18
                or not state.officers[a].alive or not state.officers[b].alive
                or not (AGE <= _age(game,state,b) <= 45)
                or couple['owner'] not in active):
            continue
        if staff._seed(f'family:{state.seed}:{a}:{b}:{now}') % 100 >= (6,5,4,3)[counts[i]]:
            continue
        people = state.extension['civil_staff']
        if people['next_id'] > 1000000:
            continue
        key = f"clerk-{people['next_id']:06d}"
        people['next_id'] += 1
        gender_roll = staff._seed(_child_seed(state,key,a,b,now)) % 2
        children[key] = dict(pair=i, birth=now, art_version=art.EDITION, sibling=siblings[i,gender_roll], origin=couple['origin'].copy(),
                             stats=[_stats(state.officers[k]) for k in (a,b)])
        if couple['owner'] == state.player:
            person = _child_record(game,state,key)
            game._note(state,' · '.join(game.person_name(state,k) for k in (a,b))+'　誕生　'+person['name'])


def view(game, state):
    pool = state.extension[FIELD]
    families = []
    visible = {}
    for index,row in enumerate(pool['couples']):
        a, b = row['parents']
        if state.player not in (row['owner'], state.officers[a].faction_id, state.officers[b].faction_id):
            continue
        entry = dict(row, children=[], widowed=not (state.officers[a].alive and state.officers[b].alive))
        families.append(entry)
        visible[index] = entry
    for key,child in pool['children'].items():
        if child['pair'] not in visible:
            continue
        person = _child_record(game,state,key)
        visible[child['pair']]['children'].append(dict(
            key=key, name=person['name'], female=person['gender']=='female',
            portrait=person['portrait'], stats=[person['profile'][k] for k in STATS],
            origin=child['origin'], birth=child['birth'], age=_age(game,state,key),
            serving=key in state.officers, alive=key not in state.officers or state.officers[key].alive))
    return dict(candidates=list(_candidates(game,state)), families=families, rate=female_rate(state))


def validate(game, state):
    pool = state.extension[FIELD]
    now = staff.month_index(state)
    def valid(condition):
        if not condition:
            raise ValueError('Family register')
    valid(isinstance(pool,dict) and set(pool)=={'version','month','couples','children'}
          and type(pool['version']) is int and pool['version']==1
          and type(pool['month']) is int and pool['month']==now
          and isinstance(pool['couples'],list) and isinstance(pool['children'],dict))
    counts, latest, siblings = Counter(), {}, Counter()
    for key,child in sorted(pool['children'].items(),key=lambda r:(len(r[0]),r[0])):
        valid(isinstance(key,str) and staff._ID.fullmatch(key) and
              key == f"clerk-{int(key[6:]):06d}" and 1 <= int(key[6:]) < state.extension['civil_staff']['next_id']
              and isinstance(child,dict) and set(child)-{'art_version'}=={'pair','birth','origin','stats','sibling'}
              and ('art_version' not in child or staff._int(child['art_version'],2,art.EDITION))
              and staff._int(child['pair'],0,len(pool['couples'])-1)
              and staff._int(child['birth'],0,now))
        i = child['pair']
        union = pool['couples'][i]
        valid(isinstance(union,dict) and child['origin']==union['origin']
              and child['birth']-latest.get(i,union['start']-9)>=18
              and isinstance(child['stats'],list) and len(child['stats'])==2
              and all(isinstance(stats,list) and len(stats)==5 and all(staff._int(n,1,100) for n in stats)
                      for stats in child['stats']))
        a,b = union['parents']
        sex = staff._seed(_child_seed(state,key,a,b,child['birth'])) % 2
        valid(type(child['sibling']) is int and child['sibling']==siblings[i,sex])
        siblings[i,sex] += 1
        latest[i] = child['birth']
        counts[i] += 1
        valid(counts[i]<=LIMIT)
        if key in state.officers:
            valid(now-child['birth']>=AGE*12 and
                  state.extension['civil_staff']['people'][key].get('birth_month')==child['birth'])
    busy = set()
    for i,row in enumerate(pool['couples']):
        valid(isinstance(row,dict) and set(row)=={'parents','owner','home','kind','start','origin'}
              and row['home'] in state.cities and row['owner'] in game.catalog.factions
              and row['kind'] in ('internal','seek','treaty','history')
              and staff._int(row['start'],0,now) and isinstance(row['parents'],list)
              and len(row['parents'])==2 and isinstance(row['origin'],dict)
              and all(k in art.REGIONS and staff._int(v,1,1024) for k,v in row['origin'].items())
              and sum(row['origin'].values())==1024)
        a,b = row['parents']
        for k in (a,b):
            valid(type(k) in (int,str) and k in state.officers and k not in busy)
            if k in pool['children']:
                child = pool['children'][k]
                valid(child['pair'] < i and row['start']-child['birth'] >= AGE*12)
            else:
                valid(row['start']//12 - (game.person_definition(state,k).birth_year or 400) >= AGE)
        valid(not female(state,state.officers[a]) and female(state,state.officers[b])
              and not _relatives(state,a).intersection(_relatives(state,b)))
        if state.officers[a].alive and state.officers[b].alive:
            busy.update((a,b))
