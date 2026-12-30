"""One additional city settlement per turn, after the original quake receipts.

The exposure is recorded after 1.4 displacement. Resident fatalities, household
moves and the army's conserved soldier count are three distinct accounts.
"""
from collections import Counter, defaultdict

from . import epidemics, seismic_belts, city_development, seismic_cascades as cascades, seismic_recovery as recovery
from .officers import OFFICER_TROOP_CAP

DETAILS = {'degree', 'wave', 'causes', 'before', 'offset', 'loss', 'roster', 'staff', 'timers', 'relief'}
MAXIMUM = dict(gold=10**8, grain=10**8, reserves=10**8, preparedness=100, damage=50,
               wall=100, **city_development.LIMITS)
LOSSES = {'gold', 'grain', 'reserves', 'land', 'industry', 'governance', 'damage', 'wall', 'dead', 'displaced'}
STAFF = {'troops', 'injured', 'health'}
UNIT = city_development.POPULATION_UNIT
WALL_WORK = 5


def sites(state):
    return state.extension.get('road_disasters', {}).get(cascades.FIELD, {})


def wall_loss(state, key):
    return sites(state).get(key, {}).get('wall', 0)


def spirit_penalty(wall):
    # Applied once to the defending side's existing battle snapshot.
    return (wall+3)//4


def _staff(roster, rate, wound):
    """Carry fractional losses through the roster, so splitting a unit has no benefit."""
    carry = 0
    for troops, health in roster:
        lost, carry = divmod(troops*rate + carry, 10000)
        yield lost, min(max(0, health-1), wound)


def estimate(degree, wave, causes, before, offset, roster, *, revised=False, gradual=False, step=UNIT):
    """All coefficients are scenario tuning, not historical casualty estimates."""
    from . import granary_safety
    grade = max(0, degree-6)
    hazard = max(wave, 3 if 'outburst' in causes else 0,
                 2 if causes & {'spread', 'backwater', 'debris'} else 0)
    ground = int('liquefaction' in causes)
    fire = int(bool(causes & {'fire', 'spread'}))
    illness = int('illness' in causes)
    extra = illness if revised else 0
    force = max(grade, hazard, int('shaking' in causes))
    residual = 100-before['preparedness']*2//3
    monthly = offset['monthly']
    # Only the greater exposure is charged for shared stock, facilities and
    # evacuations. A monthly inundation already paid for its crops and goods.
    water = hazard if monthly != 'flood' else 0
    physical = max(grade, water)
    farm = max(grade, water, int('slide' in causes))
    risk = max(force, illness)

    def percent(k, rate):
        return before[k]*rate*residual//10000

    def people(per_10000, unit=UNIT):
        return before['population']*per_10000*residual//(1000000*unit)*unit

    dead = people((0, 8, 50, 160)[force] + (0 if gradual else 30*illness + 60*extra))
    displaced = min(before['population']-dead, max(0, people(120*hazard, step)-offset['people']))
    grain = (before['grain']+offset['grain'])*water*4*residual*(100-10*offset['level'])//1000000
    wall = min(100-before['wall'], ((force*6+ground*5)*residual+99)//100)
    housing = min(50-before['damage'], max(0, (3*water*residual+99)//100-offset['damage']))
    loss = dict(dead=dead, displaced=displaced, wall=wall, damage=housing,
                governance=min(before['governance'], ((2*risk+2*illness+4*extra)*residual+99)//100),
                land=0 if monthly else percent('land', 2*farm+3*ground),
                industry=0 if monthly == 'flood' else percent('industry', 2*physical+2*fire+2*ground),
                gold=0 if monthly == 'flood' else percent('gold', physical+fire),
                grain=0 if monthly else max(0, grain-offset['grain']),
                reserves=0 if monthly == 'drought' else percent('reserves', risk+extra))
    if 'credit' in offset:
        loss['grain'] = max((granary_safety.debit(before['grain'], amount, offset['credit'],
                             offset['flood_guard' if kind == 'flood' else 'guard'])
                             for kind, amount in granary_safety.cascade(wave, causes)), default=0)
    rate = ((0, 50, 150, 350)[risk]+50*extra)*residual//100
    wound = ((2*force+3*illness+3*extra)*residual+99)//100
    units = list(_staff(roster, rate, wound))
    staff = dict(troops=sum(n for n, _ in units), injured=sum(h > 0 for _, h in units),
                 health=sum(h for _, h in units))
    return loss, staff, units


def _settle(game, state, key, hit, site, timers, relief, monthly, absent):
    from . import granary_safety
    from . import events, facilities, public_granary
    city = state.cities[key]
    facility = state.extension['facilities']['cities'][key]
    district = state.extension['city_development']['cities'][key]
    before = dict(gold=city.gold, grain=city.grain, reserves=city.reserves, wall=site['wall'],
                  damage=facility['damage'], preparedness=facility['preparedness'],
                  **{k: district[k] for k in city_development.LIMITS})
    offset = dict(monthly=monthly, grain=hit.grain, people=hit.people, damage=hit.damage,
                  level=state.extension.get(public_granary.POOL, {}).get('levels', {}).get(key, 0))
    if granary_safety.enabled(state):
        residual = 100-before['preparedness']*2//3
        offset.update(granary_safety.protection(state, key, 'tsunami', residual, offset['level']))
        offset['flood_guard'] = granary_safety.protection(state, key, 'flood', residual, offset['level'])['guard']
    residents = [state.officers[i] for i in city.roster.officer_ids
                 if facilities._resident(game, state, city, i, absent=absent)]
    roster = [[o.troops, o.health] for o in residents]
    loss, staff, units = estimate(hit.degree, hit.wave, hit.causes, before, offset, roster,
                                  revised=seismic_belts.refugees(state), gradual=epidemics.enabled(state), step=seismic_belts.population_step(state))
    city.gold -= loss['gold']
    if 'credit' in offset:
        for kind, amount in granary_safety.cascade(hit.wave, hit.causes):
            exposure = granary_safety.protection(state, key, kind, residual, offset['level'])
            granary_safety.charge(state, city, kind, amount, exposure=exposure)
        if before['grain']-city.grain != loss['grain']:
            raise ValueError('Seismic granary settlement mismatch')
    else:
        city.grain -= loss['grain']
    city.reserves -= loss['reserves']
    for officer, (lost, wound) in zip(residents, units):
        officer.troops -= lost
        officer.health -= wound
    state.soldiers['lost'] += loss['reserves']+staff['troops']
    for metric in ('land', 'industry', 'governance'):
        district[metric] -= loss[metric]
    district['population'] -= loss['dead'] + loss['displaced']
    facility['damage'] += loss['damage']
    if 'illness' in hit.causes and epidemics.enabled(state):
        strength = sum(o.troops for o in residents)
        epidemics.start(state, key, 'quake', pressure=epidemics.pressure_score(state,key,strength))
    site['dead'] += loss['dead']
    site['wall'] += loss['wall']
    if loss['damage'] or loss['displaced'] or loss['wall']:
        recovery.add(state, key, loss['damage'], loss['displaced'])
    if loss['land'] or loss['damage']:
        harvest = state.extension['facilities'].get('harvest')
        if harvest is not None:
            harvest['disasters'][key] = state.year
    details = dict(degree=hit.degree, wave=hit.wave, causes=sorted(hit.causes), before=before,
                   offset=offset, roster=roster, loss=loss, staff=staff, timers=timers, relief=relief)
    events.emit(game, state, 'quake_damage', audience='world', city_ids=[key], details=details)


def advance(game, state, pool, reports, monthly_losses):
    """Run only inside the guarded road-disaster clock, before automatic rehousing."""
    from . import facilities, linked_weather, road_disasters
    ledger = pool[cascades.FIELD]
    previous = {key: site['timers'] for key, site in ledger.items() if site['timers']}
    if not reports and not previous:
        return
    paid = {r['city']: r['disaster'] for r in monthly_losses}
    weather = paid if linked_weather.enabled(state) else {}
    impacts, following = cascades.collect(game.catalog, state.cities, state.seed, state.turn,
                                          state.month, reports, previous, weather=weather)
    cut = {key for row in road_disasters.active(state) for key in road_disasters.endpoints(row['route'])}
    absent = None
    for key in sorted(impacts.keys() | previous.keys()):
        hit = impacts[key]
        old = previous.get(key, {})
        timers = following.get(key, {})
        home = recovery.sites(state).get(key, {})
        waiting = home.get('waiting', 0)
        relief = dict(damage=home.get('damage', 0), waiting=waiting,
                      cutoff=key in cut or 'port' in old or 'lake' in old
                      or state.cities[key].grain < waiting)
        preparedness = state.extension['facilities']['cities'][key]['preparedness']
        cascades.local(game.catalog, state.seed, state.turn, state.month, key, hit, old,
                       timers, relief, preparedness, water=weather.get(key), revised=seismic_belts.refugees(state))
        if not hit.causes and key not in ledger:
            continue
        site = ledger.setdefault(key, dict(dead=0, wall=0, timers={}))
        site['timers'] = timers
        if hit.causes:
            if absent is None:
                absent = game._march_ids(state) | facilities._battle_ids(state)
            _settle(game, state, key, hit, site, timers, relief, paid.get(key, ''), absent)
    pool['waterways'] = cascades.interruptions(game.catalog, ledger)


def _int(value, cap=2**53-1):
    return type(value) is int and 0 <= value <= cap


def _timers(timers):
    return (type(timers) is dict and timers.keys() <= cascades.TIMES.keys()
            and all(_int(n, cascades.TIMES[k]) and n for k, n in timers.items()))


def _numbers(row, keys):
    return type(row) is dict and row.keys() == keys and all(map(_int, row.values()))


def validate(catalog, state, pool):
    ledger = pool[cascades.FIELD]
    if type(ledger) is not dict or not ledger.keys() <= state.cities.keys():
        raise ValueError('Invalid seismic aftermath cities')
    ports, rivers = catalog.seismic_waterways
    for key, site in ledger.items():
        if (type(site) is not dict or set(site) != {'wall', 'dead', 'timers'}
                or not _int(site['wall'], 100) or not _int(site['dead']) or site['dead'] % UNIT
                or site['wall'] and key not in recovery.sites(state)
                or not _timers(site['timers']) or 'port' in site['timers'] and key not in ports
                or 'lake' in site['timers'] and (key not in rivers or rivers[key][0] not in state.cities)):
            raise ValueError('Invalid seismic aftermath ledger')
    if (pool['waterways'] != cascades.interruptions(catalog, ledger)
            or not all(type(n) is int for n in pool['waterways'].values())):
        raise ValueError('Seismic water route mismatch')


def validate_event(state, row):
    from . import granary_safety
    from .road_disasters import date_at
    d = row['details']
    if (state.extension.get('road_disasters', {}).get('version') not in cascades.VERSIONS
            or row['audience'] != 'world' or len(row['city_ids']) != 1 or row['person_ids']
            or row['factions'] or date_at(state, row['turn']) != [row['year'], row['month'], row['day']]
            or set(d) != DETAILS or not _int(d['degree'], 9) or 0 < d['degree'] < 6
            or not _int(d['wave'], 3) or not _timers(d['timers'])
            or type(d['causes']) is not list or not d['causes']
            or any(type(c) is not str or c not in cascades.CAUSES for c in d['causes'])
            or sorted(set(d['causes'])) != d['causes']
            or bool(d['wave']) != ('tsunami' in d['causes'])
            or d['degree'] >= 7 and 'shaking' not in d['causes']
            or d['degree'] < 6 and 'shaking' in d['causes']
            or not _numbers(d['before'], MAXIMUM.keys()) or not _numbers(d['loss'], LOSSES)
            or not _numbers(d['staff'], STAFF) or type(d['roster']) is not list
            or any(type(pair) is not list or len(pair) != 2 or not _int(pair[0], OFFICER_TROOP_CAP)
                   or not _int(pair[1], 255) for pair in d['roster'])):
        raise ValueError('Invalid earthquake damage receipt')
    offset, before, relief = d['offset'], d['before'], d['relief']
    fields = {'monthly', 'level', 'grain', 'people', 'damage'}
    if granary_safety.enabled(state):
        fields.update(('credit', 'guard', 'flood_guard'))
        if (type(offset) is not dict or not _int(offset.get('credit'), 10**8-before['grain'])
                or not _int(offset.get('guard'), 15000) or not _int(offset.get('flood_guard'), 15000)):
            raise ValueError('Invalid granary exposure')
    if (any(before[k] > cap for k, cap in MAXIMUM.items())
            or not city_development.valid_population(before['population'],state)
            or type(offset) is not dict or set(offset) != fields
            or offset['monthly'] not in ('', 'flood', 'drought') or not _int(offset['level'], 3)
            or not _int(offset['damage'], before['damage']) or not _int(offset['grain'], 10**8-before['grain'])
            or not _int(offset['people'], MAXIMUM['population']-before['population'])
            or type(relief) is not dict or set(relief) != {'waiting', 'damage', 'cutoff'}
            or type(relief['cutoff']) is not bool or not _int(relief['waiting']) or relief['waiting'] % seismic_belts.population_step(state)
            or not _int(relief['damage'], before['damage'])):
        raise ValueError('Invalid seismic exposure')
    loss = d['loss']
    if (loss['dead'] % UNIT or loss['displaced'] % seismic_belts.population_step(state)
            or loss['dead']+loss['displaced'] > before['population']
            or loss['damage']+before['damage'] > 50 or loss['wall']+before['wall'] > 100
            or d['staff']['injured'] > len(d['roster'])
            or any(loss[k] > before[k] for k in ('land', 'industry', 'governance', 'gold', 'grain', 'reserves'))):
        raise ValueError('Seismic loss outside exposure')


def validate_loaded(catalog, state, items):
    """Replay sparse warning transitions, never debit on load.

    A truncated history lacks the incoming timers. Wait one maximum timer
    horizon before requiring complete coverage. Damage receipts still verify
    their arithmetic, calendar and cumulative lower bounds individually.
    """
    from .road_disasters import date_at
    ledger = sites(state)
    from . import linked_weather
    linked = linked_weather.enabled(state)
    reports, receipts, monthly = defaultdict(list), defaultdict(dict), defaultdict(dict)
    deaths, walls = Counter(), Counter()
    latest = {}
    complete = not items or items[0]['id'] == 1
    cutoff = 0 if complete else items[0]['turn']
    for item in items:
        turn, d = item['turn'], item['details']
        if item['kind'] == 'earthquake':
            reports[turn].append(d)
        elif item['kind'] == 'city_disaster':
            # Linked weather runs after turn increment, legacy water before it.
            monthly[turn if linked else turn+1][item['city_ids'][0]] = d['disaster']
        elif item['kind'] == 'quake_damage':
            # Recalculate only on load. Ordinary orders validate the bounds
            # without recalculating a hundred historical city settlements.
            loss, staff, _ = estimate(d['degree'], d['wave'], set(d['causes']),
                                      d['before'], d['offset'], d['roster'], revised=seismic_belts.refugees(state),
                                      gradual=epidemics.enabled(state), step=seismic_belts.population_step(state))
            if (loss, staff) != (d['loss'], d['staff']):
                raise ValueError('Seismic loss mismatch')
            key = item['city_ids'][0]
            if key in receipts[turn] or key not in ledger:
                raise ValueError('Duplicate or missing damage site')
            receipts[turn][key] = d
            if (complete or key in latest) and d['before']['wall'] > walls[key]:
                raise ValueError('Unrecorded wall damage')
            latest[key] = turn
            deaths[key] += d['loss']['dead']
            walls[key] = d['before']['wall']+d['loss']['wall']
    if complete and ledger.keys() != deaths.keys():
        raise ValueError('Missing seismic damage history')
    horizon = max(cascades.TIMES.values())
    turns = sorted({t+i for t in reports.keys() | receipts.keys() for i in range(horizon+1)
                    if t+i <= state.turn})
    previous = {}
    for turn in turns:
        year, month, _ = date_at(state, turn)
        weather = monthly[turn] if linked else {}
        hits, following = cascades.collect(catalog, catalog.active_city_ids(year, month),
                                          state.seed, turn, month, reports[turn], previous, weather=weather)
        strict = complete or turn > cutoff+horizon
        for key in hits.keys() | previous.keys() | receipts[turn].keys():
            hit = hits[key]
            d = receipts[turn].get(key)
            if d is None:
                if strict and hit.causes:
                    raise ValueError('Missing secondary damage receipt')
                continue
            timers = following.setdefault(key, {})
            cascades.local(catalog, state.seed, turn, month, key, hit, previous.get(key, {}),
                           timers, d['relief'], d['before']['preparedness'], water=weather.get(key), revised=seismic_belts.refugees(state))
            offset = d['offset']
            if strict and (sorted(hit.causes) != d['causes'] or hit.degree != d['degree']
                           or hit.wave != d['wave'] or timers != d['timers']
                           or (hit.damage, hit.grain, hit.people) !=
                           (offset['damage'], offset['grain'], offset['people'])
                           or offset['monthly'] != monthly[turn].get(key, '')):
                raise ValueError('Seismic cascade history mismatch')
            following[key] = d['timers']
        previous = {k: v for k, v in following.items() if v}
    for key, site in ledger.items():
        known = complete or key in latest or state.turn > cutoff+horizon
        if (site['dead'] < deaths[key] or complete and site['dead'] != deaths[key]
                or key in latest and site['wall'] > walls[key]
                or known and site['timers'] != previous.get(key, {})):
            raise ValueError('Seismic aftermath balance')
