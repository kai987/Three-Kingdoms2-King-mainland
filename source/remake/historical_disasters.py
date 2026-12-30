"""Dated shocks, opt-in from Disaster 1.8. Dates are campaign months.
Population, price and force changes are game parameters, not historical estimates.
"""
from typing import NamedTuple

from . import seismic_belts, epidemics

VERSION = seismic_belts.HISTORY_VERSION
EVENT = 'disaster_chronicle'
DETAILS = {'episode', 'people', 'recruits', 'troops', 'crop', 'premium'}
SANFU = ('jingzhao', 'fengyi', 'fufeng')
PLAIN = ('dongjun', 'chenliu', 'jiyin', 'shanyang', 'dongping')
RIVER = ('nanjun', 'jiangxia', 'chaisang', 'changsha', 'wuchang', 'yiling')


class Episode(NamedTuple):
    year: int
    month: int
    title: str
    sites: tuple
    crop: int = 0
    premium: int = 0
    mortality: int = 0


EPISODES = {
    'sanfu': Episode(194, 4, '興平元年・三輔大旱', SANFU, 25, 3),
    'swarm': Episode(194, 6, '興平元年・蝗群蔽野', SANFU + PLAIN, 55, 8),
    'famine': Episode(194, 7, '興平元年・關中與兗州大饑', SANFU + PLAIN, 75, 14, 1),
    'chibi': Episode(208, 12, '建安十三年・赤壁軍疫', RIVER),
    'jianan': Episode(217, 11, '建安二十二年・北方大疫',
                      ('wei', 'yingchuan', 'henan', 'chenliu', 'dongjun', 'qiao', 'runan'), mortality=2),
    'luoyang': Episode(275, 12, '咸寧元年・洛陽大疫', ('henan',), mortality=5),
}
DATES = {(e.year, e.month): name for name, e in EPISODES.items()}

# Scenario pacing only. No city-by-city chronology survives. The original
# seven-city entry above stays intact for historical saves.
JIANAN_WAVES = {
    0: ('wei','zhao','julu','anping','qinghe','pingyuan','henei','bohai'),
    3: ('yingchuan','henan','chenliu','dongjun','qiao','runan',
        'jiyin','shanyang','dongping','taishan','jinan','qi'),
    6: ('hefei','jiujiang','lujiang','guangling','pengcheng','xiapi','donghai',
        'jingzhao','fengyi','fufeng','nanyang','xiangyang','jiangxia','nanjun'),
}
# The outer groups are a campaign scenario, not additional historical claims.
LUOYANG_WAVES = {
    0: ('henan',),
    3: ('henei','hongnong','yingchuan'),
    6: ('hedong','chenliu','nanyang','wei'),
}
WAVES = {'jianan': JIANAN_WAVES, 'luoyang': LUOYANG_WAVES}
OFFSETS = {name: {key: tick for tick, keys in waves.items() for key in keys}
           for name, waves in WAVES.items()}


def _regional(state, name):
    return ((name == 'jianan' and epidemics.dynamic(state))
            or (name == 'luoyang' and epidemics.impacts(state)))


def delay(state, name, key):
    return OFFSETS[name][key] if _regional(state,name) else 0


def _cities(state, name, elapsed=0):
    if _regional(state,name):
        return tuple(key for key, offset in OFFSETS[name].items() if offset <= elapsed)
    return EPISODES[name].sites


# Campaign hotspots, not estimates of historical deaths. At onset, allocate
# 40% of the combined population, including (not in addition to) the worst cities.
HOTSPOTS = frozenset(('wei', 'yingchuan', 'henan', 'nanyang'))


def jianan_targets(basis):
    targets = {}
    residents = assigned = 0
    for keys in JIANAN_WAVES.values():
        group = {k:basis[k][0] for k in keys if k in basis and basis[k][0]}
        residents += sum(group.values())
        budget = (residents*40+50)//100 - assigned
        severe = {k:(n*70+50)//100 for k,n in group.items() if k in HOTSPOTS}
        # A depopulated hinterland may make both targets impossible. The
        # combined limit takes precedence. Never borrow people from later waves.
        remaining = min(sum(severe.values()), budget)
        for part, amount in ((severe, remaining),
                             ({k:n for k,n in group.items() if k not in HOTSPOTS}, budget-remaining)):
            total = sum(part.values())
            if not total:
                targets.update(dict.fromkeys(part, 0))
                continue
            running = prior = 0
            for key, n in part.items():
                running += n
                upto = (amount*running + total//2)//total
                targets[key] = upto-prior
                prior = upto
            assigned += amount
    return targets


def _allocate_wave(state, name, basis, offset):
    if name == 'jianan' and seismic_belts.seasonal(state) and offset in JIANAN_WAVES:
        targets = jianan_targets(basis)
        for key in JIANAN_WAVES[offset]:
            if key in targets:
                disease = epidemics.sites(state)[key]
                quota = targets[key]
                disease.update(quota=quota, rate=(quota*10000+disease['basis']//2)//disease['basis'])


def _next_wave(state, row):
    # Only append when due. A later wave must see the population after migration.
    name = row['episode']
    for key in WAVES[name].get(state.turn-row['turn'], ()):
        if key not in state.cities or key in row['basis']:
            continue
        residents = state.extension['city_development']['cities'][key]['population']
        row['basis'][key] = [residents, 0, []]
        epidemics.start(state,key,name)
    _allocate_wave(state, name, row['basis'], state.turn-row['turn'])


def ledger(state):
    return getattr(state, 'extension', {}).get('road_disasters', {}).get('chronicle')


def active(state):
    history = ledger(state)
    if not history:
        return None
    key = history[-1]['episode']
    e = EPISODES[key]
    if state.year == e.year and (state.month == e.month or key == 'sanfu' and state.month == 5):
        return e
    return None


def premium(state, city):
    event = active(state)
    base = event.premium if event and city in event.sites else 0
    if state.extension.get('public_granary', {}).get('version') == 2:
        from . import regional_hazards
        return base + regional_hazards.current(state).get(city, {}).get('drought', 0)
    return base


def military_cost(state, battle, side, day):
    if day > 3 or active(state) is not EPISODES['chibi'] or battle['target'] not in RIVER:
        return 0
    return 3 if battle['attacker' if side == 'attackers' else 'defender'] == 'wei' else 0


def chibi_percent(state):
    # Disaster 1.16 folds two points of desertion into the single army receipt.
    if epidemics.impacts(state):
        return 27
    return 25 if state.extension['road_disasters']['version'] in seismic_belts.LINKED_VERSIONS else 10


def sick(n, percent=10):
    return max(0, min(n-1, (n*percent+99)//100))


def mortality(state, name):
    if epidemics.enabled(state) and name in ('jianan','luoyang'):
        return 0
    if seismic_belts.refugees(state):
        return {'jianan': 6, 'luoyang': 15}.get(name, EPISODES[name].mortality)
    return EPISODES[name].mortality


def losses(name, basis, percent=10, *, rate=None):
    population, recruits, troops = basis
    rate = EPISODES[name].mortality if rate is None else rate
    people = population * rate // 10000 * 100
    return people, recruits // 10, sum(sick(n, percent) for n in troops)


def crop_floor(state, city, stamp):
    # During rollover the state's date is already the next month.
    history = ledger(state)
    if not history:
        return 0
    e = EPISODES[history[-1]['episode']]
    start = e.year*12 + e.month
    if (stamp == start or e is EPISODES['sanfu'] and stamp == start+1) and city in e.sites:
        return e.crop
    return 0


def exposure_key(journey, keys, work=None):
    from .seismic_field import position
    spot = position(journey,work)
    # A completed column is queued at its destination until arrivals.
    endpoints = (spot[1],spot[0]) if spot else (journey['quote']['path'][-1],)
    return next((k for k in endpoints if k in keys), None)


def march_losses(before, percent=10):
    return {key: n-sick(n, percent) for key,n in before.items()}


def validate_march(book, quote, positions, state, owner):
    from . import winter_travel
    from .road_disasters import date_at
    from .officers import OFFICER_TROOP_CAP
    r = book['chibi']
    if (owner != 'wei' or ledger(state) is None or type(r) is not dict
            or set(r) != {'tick','after_risks','before','after','city'}
            or type(r['tick']) is not int or r['tick'] % 10 or r['tick'] <= book['start_tick']
            or r['tick'] not in positions or date_at(state,r['tick']//10+1) != [208,12,1]
            or type(r['before']) is not dict or not r['before'] or type(r['after']) is not dict
            or type(r['after_risks']) is not int or r['after_risks'] != 0
            or any(type(n) is not int or not 1 <= n <= OFFICER_TROOP_CAP
                   for n in (*r['before'].values(),*r['after'].values()))
            or r['after'] != march_losses(r['before'], chibi_percent(state))):
        raise ValueError('Battlefront sickness receipt')
    scale = 1 if 'winter' in book else winter_travel.QUANTA
    key = exposure_key(dict(quote=quote), RIVER, positions[r['tick']]*scale)
    if not key or key != r['city']:
        raise ValueError('Battlefront sickness location')


def exposed(game, state, keys):
    """One pass over marching forces. No officers in both a column and garrison."""
    from . import facilities, seismic_field
    units = {k: [] for k in keys}
    absent = game._march_ids(state) | facilities._battle_ids(state)
    for key in keys:
        city = state.cities[key]
        if city.owner == 'wei':
            units[key].extend(i for i in city.roster.officer_ids
                              if facilities._resident(game, state, city, i, absent=absent))
    for kind, army, journey in seismic_field.columns(state):
        if kind != 'march' or army['owner'] != 'wei':
            continue
        book = journey['supply']
        tick = (state.turn-1)*10
        if book['closed_tick'] is not None or book['clock_tick'] != tick:
            continue
        key = exposure_key(journey, units)
        if key:
            ids = [i for i in army['officers'] if state.officers[i].alive
                   and state.officers[i].faction_id == 'wei' and state.officers[i].troops]
            if ids:
                before = {str(i): state.officers[i].troops for i in ids}
                book['chibi'] = dict(tick=tick, after_risks=0, before=before,
                                     after=march_losses(before, chibi_percent(state)), city=key)
                units[key].extend(ids)
    return units


def details(row):
    percent = row.get('attrition', 10)
    name = row['episode']
    e = EPISODES[name]
    impacts = (losses(name, v, percent, rate=row.get('mortality')) for v in row['basis'].values())
    people, recruits, soldiers = map(sum, zip(*impacts))
    return dict(episode=name, crop=e.crop, premium=e.premium, people=people,
                recruits=recruits, troops=soldiers)


def advance(game, state):
    """After the new period's ordinary impacts, under road_disasters.settle."""
    if state.day != 1:
        return
    history = ledger(state)
    if history and _regional(state, history[-1]['episode']):
        _next_wave(state,history[-1])
    name = DATES.get((state.year, state.month))
    if not name:
        return
    e = EPISODES[name]
    keys = [k for k in _cities(state,name) if k in state.cities]
    if not keys:
        return
    groups = exposed(game, state, keys) if name == 'chibi' else {}
    basis = {}
    rate = mortality(state, name)
    for key in keys:
        city = state.cities[key]
        district = state.extension['city_development']['cities'][key]
        officers = [state.officers[i] for i in groups.get(key, ()) if state.officers[i].troops]
        basis[key] = [district['population'] if e.mortality else 0,
                      city.reserves if name == 'famine' and city.owner == 'wei' else 0,
                      [o.troops for o in officers]]
        people, recruits, troops = losses(
            name, basis[key], chibi_percent(state), rate=rate)
        district['population'] -= people
        if name in epidemics.DATED and (name != 'chibi' or troops):
            epidemics.start(state, key, name)
        if name == 'famine' and seismic_belts.refugees(state):
            from . import refugees
            refugees.displace(state, key, 'hunger', refugees.share(district['population'], 400, state))
        city.reserves -= recruits
        if name == 'chibi' and officers:
            from . import epidemic_effects
            epidemic_effects.chibi_training(state,key,officers)
        for officer in officers:
            officer.troops -= sick(officer.troops, chibi_percent(state))
        state.soldiers['lost'] += recruits + troops
    _allocate_wave(state, name, basis, 0)
    row = dict(episode=name, turn=state.turn, basis=basis)
    if name == 'chibi' and chibi_percent(state) != 10:
        row['attrition'] = chibi_percent(state)
    if rate != e.mortality:
        row['mortality'] = rate
    ledger(state).append(row)
    game._emit_event(state, EVENT, city_ids=keys, audience='world', details=details(row))
    game._note(state, e.title + '。可於路網・災情查看各城影響。')


def validate(game, state):
    """At most six receipts. Only check city membership on episode dates."""
    from .road_disasters import date_at
    from .city_development import LIMITS
    from .officers import OFFICER_TROOP_CAP
    rows = ledger(state)
    if type(rows) is not list:
        raise ValueError('Historical disaster ledger')
    required = []
    for name, e in EPISODES.items():
        turn = state.turn - ((state.year-e.year)*12+state.month-e.month)*3 - (state.day-1)//10
        if 1 <= turn <= state.turn:
            keys = set(_cities(state,name,state.turn-turn)).intersection(game.catalog.active_city_ids(e.year, e.month))
            if keys:
                required.append((name, turn, keys))
    if len(required) != len(rows):
        raise ValueError('Historical disaster count')
    for row, (name, turn, keys) in zip(rows, required):
        fields = {'turn','episode','basis'}
        if name == 'chibi' and chibi_percent(state) != 10:
            fields.add('attrition')
        if mortality(state, name) != EPISODES[name].mortality:
            fields.add('mortality')
        if (type(row) is not dict or set(row) != fields
                or 'mortality' in fields and (type(row['mortality']) is not int
                                             or row['mortality'] != mortality(state, name))
                or 'attrition' in fields and (type(row['attrition']) is not int
                                              or row['attrition'] != chibi_percent(state))
                or row['episode'] != name or type(row['turn']) is not int or row['turn'] != turn
                or type(row['basis']) is not dict or row['basis'].keys() != keys):
            raise ValueError('Historical disaster date or place')
        for entry in row['basis'].values():
            if type(entry) is not list or len(entry) != 3:
                raise ValueError('Historical disaster basis')
            people, recruits, troops = entry
            if (type(people) is not int or not 0 <= people <= LIMITS['population']
                    or people and not EPISODES[name].mortality
                    or type(recruits) is not int or not 0 <= recruits <= 10**9
                    or recruits and name != 'famine' or type(troops) is not list
                    or troops and name != 'chibi' or len(troops) > len(state.officers)
                    or any(type(n) is not int or not 1 <= n <= OFFICER_TROOP_CAP for n in troops)):
                raise ValueError('Historical disaster amounts')
    items = state.extension['events']['items']
    retained = [item for item in items if item['kind'] == EVENT]
    cutoff = items[0]['turn'] if items and items[0]['id'] != 1 else 0
    if (len({item['turn'] for item in retained}) != len(retained)
            or not {row['turn'] for row in rows if row['turn'] > cutoff} <= {i['turn'] for i in retained}):
        raise ValueError('Historical disaster receipts')
    for item in retained:
        row = next((r for r in rows if r['turn'] == item['turn']), None)
        if (not row or item['audience'] != 'world' or item['person_ids'] or item['factions']
                or date_at(state,row['turn']) != [item['year'],item['month'],item['day']]
                or item['city_ids'] != [k for k in _cities(state,row['episode']) if k in row['basis']]
                or item['details'] != details(row)
                or any(type(v) is not int for k,v in item['details'].items() if k != 'episode')):
            raise ValueError('Historical disaster report')


def view(state):
    current = active(state)
    records = []
    for row in ledger(state):
        name = row['episode']
        e = EPISODES[name]
        cells = {}
        for key, basis in row['basis'].items():
            people, recruits, troops = losses(
                name, basis, chibi_percent(state), rate=row.get('mortality'))
            cells[key] = dict(people=people, recruits=recruits, troops=troops)
            if epidemics.enabled(state) and name in epidemics.DATED and (name != 'chibi' or troops):
                cells[key]['schedule'] = epidemics.dated_profile(state,name)[1]
                if _regional(state,name):
                    offset = delay(state,name,key)
                    year, month = divmod(e.year*12+e.month-1+offset//3,12)
                    cells[key].update(wave=1+offset//3, year=year, month=month+1,
                                      active=bool(basis[0]) and state.turn < row['turn']+offset+cells[key]['schedule'])
            if 'mortality' in row:
                cells[key]['mortality'] = row['mortality']
            if name == 'chibi' and chibi_percent(state) != 10:
                cells[key]['attrition'] = chibi_percent(state)
        records.append(dict(episode=name, year=e.year, month=e.month, title=e.title,
                            crop=e.crop, premium=e.premium, cities=cells, active=e is current))
    return records
