"""Disaster 1.16. Campaign modifiers, never a medical or demographic model.

Settlement changes residents, officers and training. Readers project from
the immutable turn receipts plus orders already paid for future turns.
"""
from . import epidemics as epi

# Percent loss at Lv.4. A turn straddling phases receives both time shares.
CROPS = (5, 20, 40, 15)
GOLD = (5, 15, 30, 10)
SPIRIT = (2, 8, 20, 6)
SCALE = (0, 25, 50, 75, 100, 125)


def _factor(row, index):
    if index < len(row['ticks']):
        return row['ticks'][index][0]
    turn = row['start'] + index
    factor = 50 if row['care'] >= turn else 100
    return factor * 4 // 5 if row['isolate'] >= turn else factor


def _loss(row, index, values):
    shares = epi._interval(row['duration'], index)
    points = sum(values[phase] * span for phase, span in shares)
    factor = _factor(row, index)
    result = (points * SCALE[row['level']] * factor + 20000) // 40000
    if values is GOLD and factor in (40, 80):
        result += 10  # restricted traffic
    return result


def monthly(state, key, date):
    """Closing month's three turns. At rollover the date changes before the ledger."""
    if not epi.impacts(state):
        return 0, 0
    row = epi.sites(state).get(key)
    if not row:
        return 0, 0
    month = state.extension['road_disasters']['regional']['month']
    target = date[0]*12 + date[1]
    if target < month:
        return 0, 0
    # Income requested for next month is earned by the current three turns.
    first = state.turn - (state.turn-1)%3 + 3*max(0, target-month-1) - row['start']
    indices = range(max(0, first), min(row['duration'], first+3))
    return tuple((sum(_loss(row, i, values) for i in indices)+1)//3 for values in (CROPS,GOLD))


def spirit_penalty(state, key, owner):
    if not epi.impacts(state):
        return 0
    from . import historical_disasters as history
    row = epi.active(state, key)
    penalty = _loss(row, state.turn-row['start'], SPIRIT) if row else 0
    if owner == 'wei' and key in history.RIVER and history.active(state) is history.EPISODES['chibi']:
        penalty += 15
    return penalty


def battle_penalty(state, source, target, owner):
    """Snapshot once on entry. Source and battlefield effects do not stack."""
    if not epi.impacts(state):
        return 0
    return max(spirit_penalty(state, source, owner), spirit_penalty(state, target, owner))


def court_closed(state):
    # The December chronicle precedes the three interrupted audiences in January.
    return (epi.impacts(state) and (state.year,state.month) == (276,1)
            and any(event['episode'] == 'luoyang' for event in state.extension['road_disasters']['chronicle']))


def _train_loss(state, key, points):
    pool = state.extension.get('domestic', {}).get('cities', {}).get(key)
    if pool is not None and state.cities[key].owner != 'neutral':
        pool['morale'] = max(0, pool['morale'] - points)


def training_step(state, key, row, index, multiplier):
    # Serialized domestic.morale is training, not temporary battlefield spirit.
    grade = row['level']
    points = 0
    if index == row['duration']//4:
        points += (grade+1)//2
    if index == row['duration']//2:
        points += grade
    if points:
        _train_loss(state, key, (points*multiplier+50)//100)


def chibi_training(state, key, officers):
    # Marchers have individual snapshots. Charge a garrison only once even
    # when several of its formations are hit in the same historical event.
    if not epi.impacts(state):
        return
    units = state.extension.get('domestic',{}).get('unit_morale',{})
    local = False
    for officer in officers:
        ident = str(officer.runtime_id)
        if ident in units:
            units[ident] = max(0,units[ident]-5)
        else:
            local = True
    if local and state.cities[key].owner == 'wei':
        _train_loss(state,key,5)


def settle_peak(game, state, keys):
    """One shock on reaching peak. No daily reroll or scan per candidate."""
    if not keys:
        return
    from . import facilities, refugees, dated_events, consort_limits
    before_death = consort_limits.death_recorder(game, state)
    absent = game._march_ids(state) | facilities._battle_ids(state)
    protected = set(state.extension['leaders'].values())
    for candidates in state.extension.get('pending_succession', {}).values():
        protected.update(candidates.get('candidates', ()))
    for key in keys:
        row = epi.sites(state)[key]
        level = row['level']
        factor = row['ticks'][-1][0]
        city = state.cities[key]
        residents = epi._district(state, key)['population']
        leaving = refugees.share(residents, (level-2)*100*factor//100, state)
        refugees.displace(state, key, 'epidemic', leaving)
        sick = deaths = 0
        for ident in list(city.roster.officer_ids):
            if ident in absent:
                continue
            officer = state.officers[ident]
            if not officer.alive or officer.faction_id != city.owner:
                continue
            if epi._draw(state, key, f'officer:{ident}') % 10000 >= 5*level*factor:
                continue
            sick += 1
            injury = max(1, 4*level*factor//100)
            # Spare leaders, succession candidates, staff and the last officer.
            fatal = (officer.health <= injury and level >= 4
                     and state.extension.get('lifespan') != 'none'
                     and ident not in protected and officer.person_id in game.catalog.ids
                     and len(city.roster.officer_ids) > 1
                     and epi._draw(state, key, f'critical:{ident}') % 100 < 10)
            if fatal:
                dated_events.retire_resident(game, state, officer, city, before_death=before_death)
                deaths += 1
            else:
                officer.health = max(min(1,officer.health), officer.health-injury)
        if sick or leaving:
            city_name = game.catalog.map_cities[key]['name']
            game._note(state, f'{city_name}疫勢高峰，流離{leaving}人，染病武將{sick}人，其中病歿{deaths}人。')
