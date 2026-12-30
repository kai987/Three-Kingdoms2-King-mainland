"""Fictional campaign losses on the road-disaster clock.

Version 15 uses the opening population, version 16 the current population.
Version 17 apportions a fixed opening target by phase and current population.
Version 18 adds a pooled Jian'an budget and seasonal and flood exposure.
The credit field records permanently spared lives in v17, rounding carry
in older saves. None of these rules change campaign RNG.
"""
from collections import defaultdict
from hashlib import sha256

from . import economy_rules, seismic_belts
from .errors import GameError

FIELD = 'epidemics'
UNIT = 100
# Duration (turns), total population loss (basis points), before orders.
BANDS = ((2,4,50,200), (3,9,200,500), (9,18,500,1200),
         (18,36,1200,2500), (36,72,2500,5000))
DATED = {'jianan': (3,12,600), 'luoyang': (4,24,1500), 'chibi': (1,4,50)}
# Dated campaigns have their own duration. Lv.5 random outbreaks still last 36–72 turns.
SEVERE = {'jianan': (4,18,2500), 'luoyang': (5,18,5000)}
PRICES = {'care':60, 'isolate':40}
SOURCES = {'quake','camp','refugees','march','convoy',*DATED}
PHASES = ('latent','spread','peak','decline')
WEIGHTS = (0,2,5,1)
PHASE_SHARES = (5,25,55,15)  # Relative shares, independent of duration.


def enabled(state):
    return state.extension.get('road_disasters', {}).get('version') in seismic_belts.EPIDEMIC_VERSIONS


def dynamic(state):
    return state.extension.get('road_disasters', {}).get('version') in seismic_belts.DYNAMIC_EPIDEMIC_VERSIONS


def impacts(state):
    return getattr(state,'extension',{}).get('road_disasters',{}).get('version') in seismic_belts.IMPACT_VERSIONS


def dated_profile(state, cause):
    if impacts(state) and cause in SEVERE:
        return SEVERE[cause]
    return (3,12,1200) if cause == 'jianan' and dynamic(state) else DATED[cause]


def sites(state):
    return state.extension.get('road_disasters', {}).get(FIELD, {})


def active(state, key):
    row = sites(state).get(key)
    return row if row and state.turn < row['start'] + row['duration'] else None


def isolated(state, key):
    row = sites(state).get(key)
    return bool(row and row['isolate'] >= state.turn)


def _draw(state, key, tag):
    value = f'epidemic-v15|{state.seed}|{state.turn}|{key}|{tag}'
    return int.from_bytes(sha256(value.encode()).digest()[:4], 'big')


def _interval(duration, index):
    # Project each turn onto four equal phase windows. A two-turn episode
    # shares two phases per turn, preserving all four shares without rounding.
    left, right = 4*index, 4*(index+1)
    return [(p, min(right,(p+1)*duration)-max(left,p*duration))
            for p in range(left//duration, (right-1)//duration+1)]


def _phases(row, index):
    return [PHASES[i] for i,_ in _interval(row['duration'],index)]


def _district(state, key):
    return state.extension['city_development']['cities'][key]


def _profile(state, key):
    """Use only city-local counters. Garrison strengths are prepared once."""
    from . import seismic_recovery
    population = _district(state,key)['population']
    town = state.extension['facilities']['cities'][key]['town']
    cap = economy_rules.TOWN_AGRICULTURE[town].population_cap
    waiting = seismic_recovery.sites(state).get(key,{}).get('waiting',0)
    return population, cap, waiting


def pressure_score(state, key, troops):
    population, cap, waiting = _profile(state,key)
    city = state.cities[key]
    return (int(population >= cap) + int(2*population >= 3*cap)
            + int(waiting >= 500) + int(waiting >= 2000)
            + 2*int(not city.grain) + int(troops + city.reserves >= max(5000,population//4))
            + int(5 <= state.month <= 9))


def start(state, key, cause, *, origin=None, pressure=0):
    if not enabled(state):
        return
    rows = sites(state)
    population = _district(state,key)['population']
    if not population or (key in rows and cause not in DATED):
        return
    if cause in DATED:
        level, duration, rate = dated_profile(state,cause)
    else:
        level = min(5,1+pressure//2)
        low, high, small, large = BANDS[level-1]
        duration = low + _draw(state,key,'span') % (high-low+1)
        rate = small + _draw(state,key,'budget') % (large-small+1)
    # A dated event supersedes an existing schedule, never two debits.
    old = rows.get(key,{})
    rows[key] = dict(start=state.turn, cause=cause, origin=origin, level=level,
                     duration=duration, rate=rate, basis=population, lost=0, last=0,
                     credit=0, care=old.get('care',0), isolate=old.get('isolate',0),
                     ordered=old.get('ordered',0), ticks=[])


def _contacts(state, sources):
    """Only journeys completing this turn, never plans, return forecasts or pending camps."""
    from . import seismic_field
    incoming = defaultdict(set)
    if not sources:
        return incoming
    for move in state.extension['road_disasters']['field']['moves']:
        if move['origin'] in sources:
            incoming[move['target']].add(('refugees',move['origin']))
    for kind, unit, journey in seismic_field.columns(state):
        # Redirected armies retain their original home in source. Only
        # the current leg counts. Waiting at the gate is not a new arrival.
        origin = journey.get('journey_source',journey['source'])
        if (origin not in sources or journey['arrival_turn'] != state.turn
                or unit.get('checked_turn',0) > journey.get('departure_turn',0)):
            continue
        supply = journey['supply']
        if (supply.get('closed_tick') is None and supply.get('route_days',supply.get('elapsed_days',0)) >= journey['quote']['days']
                and unit['target'] != origin):
            incoming[unit['target']].add((kind,origin))
    return incoming


# Map's season calendar, Jan–Dec. Relative frequencies supplied for the
# campaign. The absolute scale and one-turn flood bonus are gameplay choices.
SEASONS = (15,15,17,17,17,30,30,30,11,11,11,15)
# Additional basis points in the following ten-day period. Gameplay weights,
# not measured incidence. Existing preparation and lab multipliers still apply.
FLOOD_EXPOSURE = (500, 1250, 2400)


def background(state):
    if not seismic_belts.seasonal(state):
        return {}
    regular = 3*SEASONS[state.month-1] if state.day == 1 and state.turn > 1 else 0
    risks = {k:regular for k in state.cities if _district(state,k)['population']} if regular else {}
    history = state.extension['road_disasters']['regional']['history']
    if len(history) >= 2 and history[-2]['turn'] == state.turn-1:
        for key, hits in history[-2]['hits'].items():
            if 'flood' in hits and key in state.cities and _district(state, key)['population']:
                risks[key] = regular + FLOOD_EXPOSURE[hits['flood']-1]
    return risks


def _seed(game, state, rows):
    from . import city_economy, seismic_recovery
    sources = set()
    for key,row in rows.items():
        age = state.turn-row['start']
        if (0 < age < row['duration'] and not isolated(state,key)
                and set(_phases(row,age)).intersection(('spread','peak'))):
            sources.add(key)
    incoming = _contacts(state,sources)
    camps = {k for k,r in seismic_recovery.sites(state).items() if r['waiting'] >= 500}
    risks = background(state)
    frequency = getattr(game.catalog, 'test_rates', {}).get('outbreak', 100) if risks else 100
    candidates = (camps | incoming.keys() | risks.keys()) - rows.keys()
    if not candidates:
        return
    troops = city_economy.stationed_troops(game,state,cities={k:state.cities[k] for k in candidates})
    for key in sorted(candidates):
        pressure = pressure_score(state,key,troops.get(key,0))
        contacts = sorted(incoming.get(key,()))
        exposed = bool(contacts or key in camps and pressure >= 3)
        if not exposed and key not in risks:
            continue
        defence = state.extension['facilities']['cities'][key]['preparedness']
        score = (18 if contacts else 0) + 4*pressure + min(10,3*len(contacts))
        # One campaign check per destination regardless of how many columns arrive.
        threshold = max(300,score*(100-defence//2)) if exposed else 0
        risk = risks.get(key,0)
        draw = _draw(state,key,'entry') % 10000
        if draw < threshold:
            cause, origin = contacts[0] if contacts else ('camp',None)
        elif draw < threshold + risk*frequency*(100-defence//2)//10000:
            cause, origin = ('flood' if risk >= FLOOD_EXPOSURE[0] else 'season'), None
        else:
            continue
        start(state,key,cause,origin=origin,pressure=pressure)


def _fraction(row, index, multiplier, hardship=None):
    weights = WEIGHTS if hardship is None else PHASE_SHARES
    weight = sum(weights[p]*span for p,span in _interval(row['duration'],index))
    numerator = row['rate']*weight*multiplier
    denominator = row['duration']*sum(weights)*10000*100
    if hardship is not None:
        numerator *= hardship
        denominator *= 100
    return numerator, denominator


def target(row):
    """Gross whole-person mortality budget at onset, rounded half up."""
    if 'quota' in row:
        return row['quota']
    return (row['basis'] * row['rate'] + 5000) // 10000


def _instalment(row, index, multiplier, available, spared, hardship, paid):
    """V17. Allocate today's share of the outstanding gross budget.

    Today's weight uses actual residents. The rest of the calendar uses the
    expected surviving population. Equal populations cancel, so a closed
    city follows the four phase weights. Never re-bill a protected share.
    """
    duration = row['duration']
    weight = sum(PHASE_SHARES[p]*span for p,span in _interval(duration,index))
    end = 4*(index+1)
    remaining = sum(w*max(0,min(duration,(p+1)*duration-end))
                    for p,w in enumerate(PHASE_SHARES))
    outstanding = target(row) - paid - spared
    if not available or not outstanding:
        return 0, spared
    today = weight * available * hardship
    later = remaining * max(1,row['basis']-paid) * 100
    gross = min(available, (outstanding*today + (today+later)//2)//(today+later))
    net = gross * multiplier // 100
    return net, spared + gross - net


def _payment(row, index, multiplier, available, credit, hardship=None, *, paid=None):
    if paid is not None:
        return _instalment(row,index,multiplier,available,credit,hardship,paid)
    numerator, denominator = _fraction(row,index,multiplier,hardship)
    basis = row['basis'] if hardship is None else available
    units, carry = divmod(credit + basis*numerator, denominator*UNIT)
    return min(available//UNIT,units)*UNIT,carry


def _hardship(state, key):
    # Proxy for access to relief. Waiting households are not counted twice.
    from . import seismic_recovery
    waiting = seismic_recovery.sites(state).get(key,{}).get('waiting',0)
    return 100 + 25*int(not state.cities[key].grain) + 25*int(waiting >= 500)


def advance(game, state):
    """Last operation inside road_disasters.settle. Freeze sources before new events."""
    rows = sites(state)
    revised = dynamic(state)
    for key,row in list(rows.items()):
        if state.turn >= row['start'] + row['duration'] + 3:
            del rows[key]
    _seed(game,state,rows)
    peaks = []
    severe = impacts(state)
    if severe:
        from . import epidemic_effects
    for key,row in sorted(rows.items()):
        index = state.turn-row['start']
        if index >= row['duration']:
            continue
        district = _district(state,key)
        multiplier = 50 if row['care'] >= state.turn else 100
        if row['isolate'] >= state.turn:
            multiplier = multiplier*4//5
        people = district['population']
        hardship = _hardship(state,key) if revised else None
        lost, credit = _payment(row,index,multiplier,people,row['credit'],hardship,
                                paid=row['lost'] if severe else None)
        tick = [multiplier,people]
        if hardship is not None:
            tick.append(hardship)
        row['ticks'].append(tick)
        row.update(credit=credit, last=lost, lost=row['lost']+lost)
        district['population'] -= lost
        if severe:
            epidemic_effects.training_step(state,key,row,index,multiplier)
            if row['level'] >= 3 and index == row['duration']//2:
                peaks.append(key)
        if index in (0,row['duration']-1):
            city = game.catalog.map_cities[key]['name']
            game._note(state, f"{city}疫病初起，預計持續{row['duration']}旬。" if not index else
                       f"{city}疫勢消退，累計損失{row['lost']}人。")
    if peaks:
        epidemic_effects.settle_peak(game,state,peaks)


def can_order(state, key, kind):
    row = active(state,key)
    return (row is not None and state.turn+1 < row['start']+row['duration']
            and row['ordered'] != state.turn and row[kind] <= state.turn
            and state.cities[key].gold >= PRICES[kind])


def execute(game, state, payload, owner):
    from . import facilities
    facilities._payload(payload, {'city','actor','action'})
    city = facilities._city(game,state,payload['city'],owner,kind='epidemic_response')
    actor = facilities._actor(game,state,city,payload['actor'])
    action = payload['action']
    if (not enabled(state) or type(action) is not str or action not in PRICES
            or not can_order(state,city.id,action)):
        raise GameError('本城目前無法執行此項防疫措施。')
    facilities._charge(state,city,actor,PRICES[action],kind='epidemic_response')
    row = sites(state)[city.id]
    row['ordered'] = state.turn
    row[action] = state.turn+3
    return dict(kind='epidemic_response',action=action,gold=PRICES[action])


def view(state):
    revised = dynamic(state)
    severe = impacts(state)
    result = {}
    for key,row in sites(state).items():
        index = state.turn-row['start']
        active_now = index < row['duration']
        result[key] = dict(level=row['level'], cause=row['cause'], origin=row['origin'],
                           phases=_phases(row,index) if active_now else [],
                           duration=row['duration'], remaining=max(0,row['duration']-index-1),
                           lost=row['lost'],last=row['last'] if active_now else 0,
                           care=max(0,row['care']-state.turn), isolate=max(0,row['isolate']-state.turn),
                           available=[k for k in PRICES if can_order(state,key,k)])
        if active_now and revised:
            multiplier, people, hardship = row['ticks'][-1]
            if severe:
                numerator, denominator = row['last'], max(1, people)
            else:
                numerator, denominator = _fraction(row,index,multiplier,hardship)
            result[key].update(residents=people, hardship=hardship,
                               rate_percent=round(100*numerator/denominator,5))
    projection = dict(cities=result,prices=dict(PRICES))
    if seismic_belts.seasonal(state):
        projection['seasonal'] = True
    if severe:
        from . import epidemic_effects as effects, domestic
        projection.update(impacts=True, court_closed=effects.court_closed(state))
        for key, city in result.items():
            crop, trade = effects.monthly(state,key,(state.year,state.month))
            item = sites(state)[key]
            if 'quota' in item:
                city['course_percent'] = item['rate']/100
            city.update(crop=crop, trade=trade, spirit=effects.spirit_penalty(state,key,state.cities[key].owner),
                        training=domestic.morale(state,key), target=target(item), spared=item['credit'])
    if revised:
        projection['dynamic'] = True
    return projection


def validate(state, *, replay=False):
    from . import city_development
    revised = dynamic(state)
    severe = impacts(state)
    rows = sites(state)
    if type(rows) is not dict or not rows.keys() <= state.cities.keys():
        raise ValueError('Epidemic ledger')
    quotas = {}
    seasonal = seismic_belts.seasonal(state)
    if seasonal and replay:
        from . import historical_disasters as history
        for receipt in history.ledger(state):
            if receipt['episode'] == 'jianan':
                quotas = history.jianan_targets(receipt['basis'])
    allowed = SOURCES | {'flood', 'season'} if seasonal else SOURCES
    standard = {'start','level','duration','rate','basis','lost','last','care','isolate','ordered','credit'}
    for key,row in rows.items():
        allocated = seasonal and isinstance(row,dict) and row.get('cause') == 'jianan'
        numbers = standard | {'quota'} if allocated else standard
        if (type(row) is not dict or row.keys()!=numbers|{'cause','origin','ticks'}
                or any(type(row[k]) is not int or row[k]<0 for k in numbers)
                or not 1 <= row['level'] <= 5 or not 1 <= row['start'] <= state.turn
                or type(row['cause']) is not str or row['cause'] not in allowed
                or not row['basis'] or not city_development.valid_population(row['basis'],state)
                or (not revised and row['lost'] > row['basis'])
                or (not severe and (row['lost'] % UNIT or row['last'] % UNIT))
                or (severe and row['lost'] + row['credit'] > target(row))
                or row['last'] > row['lost'] or row['ordered'] > state.turn
                or row['care'] and row['care'] == row['isolate']
                or any(0 < row[k] <= 3 for k in PRICES)
                or max(row['care'],row['isolate']) != (row['ordered']+3 if row['ordered'] else 0)):
            raise ValueError('Invalid epidemic')
        origin = row['origin']
        if ((row['cause'] in ('convoy','march','refugees')) != (origin is not None)
                or origin is not None and (type(origin) is not str or origin == key or origin not in state.cities)):
            raise ValueError('Invalid epidemic origin')
        low, high, small, large = BANDS[row['level']-1]
        age = state.turn-row['start']+1
        if allocated:
            valid = (row['quota'] <= row['basis'] and (not replay or row['quota'] == quotas.get(key))
                     and row['duration'] == 18 and row['level'] == 4
                     and row['rate'] == (row['quota']*10000+row['basis']//2)//row['basis'])
        elif row['cause'] in DATED:
            valid = dated_profile(state,row['cause']) == (row['level'],row['duration'],row['rate'])
        else:
            valid = low <= row['duration'] <= high and small <= row['rate'] <= large
        if (not valid
                or age > row['duration']+3 or type(row['ticks']) is not list
                or len(row['ticks']) != min(age,row['duration'])):
            raise ValueError('Invalid epidemic schedule')
        if replay:
            credit = total = 0
            for i,tick in enumerate(row['ticks']):
                if (type(tick) is not list or len(tick)!=(3 if revised else 2) or type(tick[0]) is not int
                        or tick[0] not in (40,50,80,100) or not city_development.valid_population(tick[1],state)
                        or revised and (type(tick[2]) is not int or tick[2] not in (100,125,150)
                                        or i == 0 and row['cause'] in DATED and tick[1] != row['basis'])):
                    raise ValueError('Invalid epidemic tick')
                turn = row['start'] + i
                for action, factors in (('care',(40,50)), ('isolate',(40,80))):
                    expiry = row[action]
                    if turn > expiry and tick[0] in factors or expiry-3 < turn <= expiry and tick[0] not in factors:
                        raise ValueError('Epidemic order duration')
                lost, credit = _payment(row,i,tick[0],tick[1],credit,tick[2] if revised else None,
                                        paid=total if severe else None)
                total += lost
            if (credit,total,lost) != (row['credit'],row['lost'],row['last']):
                raise ValueError('Epidemic balance')
    if replay:
        _check_history(state, rows)
        paid = [order['city'] for book in state.extension['command_books']['factions'].values()
                for order in book['orders'] if order['kind']=='epidemic_response']
        if sorted(paid) != sorted(k for k,row in rows.items() if row['ordered']==state.turn):
            raise ValueError('Epidemic order receipt')


def _check_history(state, rows):
    # The chronicle is validated first. A missing schedule must not erase
    # future instalments. Chibi's original basis records troops only.
    from . import historical_disasters
    dated = {}
    for item in historical_disasters.ledger(state):
        name, start_turn = item['episode'], item['turn']
        if name not in DATED:
            continue
        duration = dated_profile(state,name)[1]
        for key, basis in item['basis'].items():
            onset = start_turn + historical_disasters.delay(state,name,key)
            if state.turn >= onset + duration + 3:
                continue
            if name == 'chibi':
                if historical_disasters.losses(name,basis,historical_disasters.chibi_percent(state))[2]:
                    dated[key] = (name,onset)
            elif basis[0]:
                dated[key] = (name,onset)
                if key not in rows or rows[key]['basis'] != basis[0]:
                    raise ValueError('Missing historical epidemic')
    for key, row in rows.items():
        if (row['cause'] in DATED or key in dated) and (row['cause'],row['start']) != dated.get(key):
            raise ValueError('Epidemic date or city')
