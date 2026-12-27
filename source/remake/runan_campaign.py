"""Runan's two rendezvous, counterattacks and retreat in the Guandu campaign."""
from . import command_books, officer_relations
from .errors import GameError
from .officers import OFFICER_TROOP_CAP, recruitment_loyalty, transfer_officers

SCENARIO = 'mainland200-01'
RUNAN = 'runan'
REFUGE_CITY = 'yiyang'
FIRST_ORDER = 'historical_runan_first_mission'
REPULSE = 'historical_runan_cao_ren'
SECOND_ORDER = 'historical_runan_second_mission'
PENDING = 'runan_yiyang_grant_pending'
AUDIENCE = 'runan_yuan_audience'
SOUTHWARD = 'runan_liu_bei_to_yiyang'
UPRISING = 'historical_runan_uprising'
FIRST_JOIN = 'historical_runan_liu_pi_joins'
SECOND_JOIN = 'historical_runan_gong_du_joins'
CAI_SENT = 'runan_cai_yang_sent'
CAI_DEFEATED = 'historical_runan_cai_yang_defeated'
CAO_EXPEDITION = 'historical_runan_cao_expedition'
REFUGE = 'historical_runan_liu_biao_refuge'
JULY = (200, 7)
SEPTEMBER = (201, 9)
LIU_BEI = 'san14-candidate-0952'
LIU_PI = 'san14-candidate-0958'
GONG_DU = 'san14-candidate-0208'
YUAN_SHAO = 'san14-candidate-0035'
CAO_CAO = 'san14-candidate-0521'
CAO_REN = 'san14-candidate-0518'
CAI_YANG = 'historical-cai-yang-runan'
LIU_BIAO = 'san14-candidate-0953'
CAI_YANG_ID = 1199
LOCAL_RECRUITS = 500
PEOPLE = {
    UPRISING: (LIU_PI, YUAN_SHAO, LIU_BEI),
    FIRST_ORDER: (YUAN_SHAO, LIU_BEI),
    REPULSE: (CAO_REN, LIU_BEI),
    SECOND_ORDER: (LIU_BEI, YUAN_SHAO),
    FIRST_JOIN: (LIU_BEI, LIU_PI),
    SECOND_JOIN: (LIU_BEI, GONG_DU),
    CAI_DEFEATED: (LIU_BEI, GONG_DU, CAI_YANG),
    CAO_EXPEDITION: (CAO_CAO, LIU_BEI, GONG_DU),
    REFUGE: (LIU_BEI, LIU_BIAO, GONG_DU),
}
FACTIONS = {
    **dict.fromkeys((UPRISING, FIRST_ORDER, FIRST_JOIN, REPULSE, SECOND_ORDER, SECOND_JOIN), ('yuan_shao', 'shu', 'wei')),
    **dict.fromkeys((CAI_DEFEATED, CAO_EXPEDITION), ('wei', 'shu', 'yuan_shao')),
    REFUGE: ('shu', 'liu_biao', 'wei'),
}
CITIES = {**dict.fromkeys(PEOPLE, (RUNAN,)), REFUGE: (RUNAN, REFUGE_CITY)}
NOTES = {
    UPRISING: '汝南黄巾刘辟起兵响应袁绍。',
    FIRST_ORDER: '袁绍命刘备率兵赴汝南，与刘辟相应，扰乱许都以南。',
    REPULSE: '曹仁击退刘备所部，刘备退回向袁绍复命。',
    SECOND_ORDER: '刘备游说袁绍南联刘表，袁绍再遣刘备率本部赴汝南。',
    FIRST_JOIN: '刘备率军抵达汝南，与刘辟所部会合抗曹。',
    SECOND_JOIN: '刘备再至汝南，与龚都所部合兵。',
    CAI_DEFEATED: '刘备与龚都所部守住汝南，蔡阳在这次征讨中战死。',
    CAO_EXPEDITION: '建安六年秋，曹操亲率所部向汝南进军。',
    REFUGE: '刘备退出汝南，刘表接纳其部驻防荆州。龚都部众溃散，其本人下落不明。',
}
JOIN_DETAILS = {'troops', 'deployed'}
REFUGE_DETAILS = {'dispersed'}
SCRIPTED_EXITS = {CAI_YANG: CAI_DEFEATED, GONG_DU: REFUGE}


def configure_catalog(data):
    """Supply the two historical roster corrections only in the Guandu opening."""
    if data['id'] != SCENARIO:
        return
    people = data['people']
    existing = [row for row in people
                if row['runtime_id'] == CAI_YANG_ID or row['person_id'] == CAI_YANG]
    if existing and [(row['runtime_id'], row['person_id']) for row in existing] != [(CAI_YANG_ID, CAI_YANG)]:
        raise ValueError('Runan officer identity is already in use')
    gong = next((row for row in people if row['person_id'] == GONG_DU), None)
    if gong is None:
        return  # A reduced test catalog may leave out the Runan cast.
    source = 'https://zh.wikisource.org/zh-hant/資治通鑑/卷064'
    gong['death_year'] = 201
    gong['chronology_basis'] = '《資治通鑑》載建安六年曹操擊汝南時龔都部眾散去，龔都下落不詳。201年是本劇本的退場界線。'
    gong['chronology_design'] = dict(historical_death_year=None, last_attested_year=201, retirement_year=201)
    for row in data.get('initial_free_officers', ()):
        if row['person_id'] == GONG_DU:
            row['resolve_death_year'] = False
    if existing:
        return  # A catalog derived from a loaded catalog already includes Cai Yang.
    cai_source = 'https://zh.wikisource.org/zh-hant/三國志/卷32'
    people.append(dict(
        person_id=CAI_YANG, runtime_id=CAI_YANG_ID, name='蔡阳', aliases=['蔡陽', '蔡揚', '蔡扬', 'さいよう'],
        birth_year=165, service_year=200, death_year=201,
        chronology_basis='《三國志·先主傳》記蔡陽奉曹操命討劉備而戰死。出生年為遊戲估值，出仕年用本劇本開局。',
        chronology_design=dict(historical_birth_year=None, historical_death_year=201),
        profile=dict(health_max=80, martial_strength=62, intellect=47, virtue=60, terrain_affinity=0),
        virtue_design=dict(status='configured_default', virtue=60),
        ability_source=dict(kind='historical_authorial_game_design', source_urls=[cai_source, source],
                            notes='蔡陽奉曹操之命進攻汝南，為劉備一方所破。能力值採本作相容尺度，德按缺少數值時的60設定。')))
    data['officer_count'] += 1
    data['appearance_locations'][CAI_YANG] = 'yingchuan'
    data.setdefault('appearance_windows', {})[CAI_YANG] = [
        dict(start=list(JULY), end=[201, 9], city='yingchuan', faction='wei', resolve_death_year=True)]
    basis = 'historical_runan_campaign'
    certainty = 'historical_career_with_opening_station_inference'
    data['era_assignments'][CAI_YANG] = dict(
        source_status='historical_named_supplement', status='future', year_state='available',
        faction='wei', city='yingchuan', death_year_resolved=False,
        placement_basis=basis, planning_complete=True, posting_reference=None,
        placement_review=dict(basis=basis, historical_certainty=certainty, source_urls=[cai_source],
                              note='遊戲安排七月起在曹軍出仕，準備汝南征討。'),
        appearance_plan=dict(start=list(JULY), end=[201, 9], city='yingchuan', status='future', basis=basis))
    if completion := data.get('placement_completion'):
        completion['people'] += 1
        completion['future_plans'] += 1
        completion['reference_classes'][certainty] = completion['reference_classes'].get(certainty, 0) + 1
        completion['bases'][basis] = 1
    if coverage := data.get('coverage'):
        for key in ('library', 'configured_profiles', 'health_configured', 'affinity_configured',
                    'default_virtue_profiles', 'new_historical_people', 'placement_plans', 'future_plans'):
            if key in coverage:
                coverage[key] += 1
    from .equipment import build_initials
    data['equipment_initial'].update(build_initials(people[-1:], ()))


def migrate_calendar(catalog, state):
    """Keep already-retired Gong Du retired in a save from the earlier roster."""
    if catalog.data['id'] != SCENARIO:
        return
    previous = f'remove_after_death_year:{GONG_DU}:201'
    officer = state.officers.get(catalog.ids.get(GONG_DU))
    if previous in state.year_events and officer is not None and not officer.alive:
        state.year_events.remove(previous)
        if state.calendar_cursor > 201:
            current = f'remove_after_death_year:{GONG_DU}:202'
            if current not in state.year_events:
                state.year_events.append(current)


def _date(state):
    return state.year, state.month


def _is_ruler(state, faction, person):
    ident = state.extension['leaders'].get(faction)
    officer = state.officers.get(ident)
    return bool(officer and officer.alive and officer.person_id == person and officer.faction_id == faction)


def _commander(game, state, *, fit=True):
    commander = state.officers.get(game.catalog.ids.get(LIU_BEI))
    if not commander or not commander.alive or (fit and commander.health <= 0):
        return None
    owner = commander.faction_id
    if (owner == 'shu' and _is_ruler(state, 'shu', LIU_BEI)
            or owner == 'yuan_shao' and _is_ruler(state, 'yuan_shao', YUAN_SHAO)):
        return commander
    return None


def _local_officer(game, state, target, person, *, unavailable=None):
    ident = game.catalog.ids.get(person)
    officer = state.officers.get(ident)
    if officer is None or not officer.alive or officer.health <= 0:
        return None
    if officer.faction_id is None and state.extension['free_locations'].get(str(ident)) == target.id:
        return officer
    # A Cao recruit still stationed locally may take part in the historical revolt.
    if (officer.faction_id == target.owner == 'wei' and ident in target.roster.officer_ids
            and ident != state.extension['leaders'].get('wei')):
        unavailable = game._march_ids(state) if unavailable is None else unavailable
        if ident not in unavailable:
            return officer
    return None


def process(game, state, receipts):
    """Commit the July uprising once on the shared strategic event boundary."""
    from .historical_campaigns import _record, allied

    if game.catalog.data['id'] != SCENARIO or REFUGE in receipts:
        return
    if PENDING in receipts:
        complete_deferred_grant(game, state, receipts)
        return
    if AUDIENCE in state.extension:
        advance_audience(game, state, receipts)
        return
    target = state.cities.get(RUNAN)
    commander = _commander(game, state)
    if target is None or commander is None:
        return
    if UPRISING not in receipts:
        if (_date(state) != JULY or target.owner != 'wei' or not _is_ruler(state, 'wei', CAO_CAO)
                or not _is_ruler(state, 'yuan_shao', YUAN_SHAO) or allied(state, 'yuan_shao', 'wei')
                or not _local_officer(game, state, target, LIU_PI)):
            return
        _record(game, state, receipts, UPRISING, (RUNAN,))
    if not _is_ruler(state, 'yuan_shao', YUAN_SHAO):
        return
    if FIRST_ORDER not in receipts and FIRST_JOIN not in receipts:
        _record(game, state, receipts, FIRST_ORDER, (RUNAN,))
    elif (REPULSE in receipts and SECOND_ORDER not in receipts and SECOND_JOIN not in receipts
          and state.turn > receipts[REPULSE] and commander.runtime_id not in game._march_ids(state)
          and commander.runtime_id not in target.roster.officer_ids):
        from . import diplomacy_envoys
        residences, travelling = diplomacy_envoys._officer_cities(game, state)
        court = diplomacy_envoys._court(state, 'yuan_shao', residences, travelling)
        home = residences.get(commander.runtime_id)
        if not court or not home:
            return
        if home == court:
            _record(game, state, receipts, SECOND_ORDER, (RUNAN,))
            return
        visit = dict(officer=commander.runtime_id, home=home, court=court, stage='outward', arrived=state.turn)
        if audience_leg(game, state, visit, home, court):
            state.extension[AUDIENCE] = visit


def audience_leg(game, state, visit, origin, destination):
    from . import diplomacy_envoys
    distance = diplomacy_envoys._distances(diplomacy_envoys._roads(game, state), destination, (origin,)).get(origin)
    if distance is None:
        return False
    days = diplomacy_envoys._days(game, distance)
    visit['arrived'] = state.turn + (days + 9) // 10
    return True


def advance_audience(game, state, receipts):
    from .historical_campaigns import _record
    from . import diplomacy_envoys
    visit = state.extension[AUDIENCE]
    commander = _commander(game, state, fit=False)
    if not commander or commander.runtime_id not in state.cities[visit['home']].roster.officer_ids:
        del state.extension[AUDIENCE]
        return
    if state.turn < visit['arrived']:
        return
    if visit['stage'] == 'return':
        del state.extension[AUDIENCE]
        return
    if _is_ruler(state, 'yuan_shao', YUAN_SHAO):
        residences, travelling = diplomacy_envoys._officer_cities(game, state)
        court = diplomacy_envoys._court(state, 'yuan_shao', residences, travelling)
        if court is None:
            return
        if court != visit['court']:
            if audience_leg(game, state, visit, visit['court'], court):
                visit['court'] = court
            return
        if SECOND_ORDER not in receipts:
            _record(game, state, receipts, SECOND_ORDER, (RUNAN,))
    if audience_leg(game, state, visit, visit['court'], visit['home']):
        visit['stage'] = 'return'


def validate_audience(game, state):
    visit = state.extension[AUDIENCE]
    receipts = state.extension.get('historical_campaigns', {})
    if (not isinstance(visit, dict) or visit.keys() != {'officer','home','court','stage','arrived'}
            or visit['officer'] != game.catalog.ids.get(LIU_BEI) or game.catalog.data['id'] != SCENARIO
            or REPULSE not in receipts or SECOND_JOIN in receipts
            or visit['home'] not in state.cities or visit['court'] not in state.cities
            or visit['stage'] not in ('outward','return') or type(visit['arrived']) is not int
            or not receipts[REPULSE] <= visit['arrived'] <= 1000000):
        raise ValueError('Runan audience with Yuan Shao')


def dispatch(game, state):
    """Execute Yuan Shao's commissions and the Wei expeditions with ordinary orders."""
    from .historical_campaigns import RECEIPTS, _record, allied

    if game.catalog.data['id'] != SCENARIO:
        return
    receipts = state.extension.get(RECEIPTS, {})
    if state.extension.get(SOUTHWARD):
        leader = _commander(game, state, fit=False)
        city = state.cities[REFUGE_CITY]
        if leader is None or leader.faction_id != city.owner or city.owner != 'shu':
            del state.extension[SOUTHWARD]
        elif leader.runtime_id not in game._march_ids(state):
            if leader.runtime_id in city.roster.officer_ids or _send(game, state, city, leader, set()):
                del state.extension[SOUTHWARD]
        return
    if UPRISING not in receipts or REFUGE in receipts or PENDING in receipts or RUNAN not in state.cities:
        return
    commander = _commander(game, state, fit=SECOND_JOIN not in receipts)
    target = state.cities[RUNAN]
    if commander is None or allied(state, commander.faction_id, 'wei'):
        return
    unavailable = game._march_ids(state)
    if SECOND_JOIN not in receipts:
        if not _is_ruler(state, 'yuan_shao', YUAN_SHAO) or allied(state, 'yuan_shao', 'wei'):
            return
        if FIRST_JOIN not in receipts:
            if FIRST_ORDER in receipts and target.owner == 'wei' and _local_officer(game, state, target, LIU_PI):
                _send(game, state, target, commander, unavailable)
        elif SECOND_ORDER in receipts:
            if target.owner in ('wei', commander.faction_id) and _local_officer(game, state, target, GONG_DU):
                _send(game, state, target, commander, unavailable, companions=True)
        elif REPULSE not in receipts:
            ren = state.officers.get(game.catalog.ids.get(CAO_REN))
            if ren and ren.faction_id == 'wei' and ren.alive and target.owner in ('wei', commander.faction_id):
                _send(game, state, target, ren, unavailable)
                if target.owner == 'wei' and ren.runtime_id in target.roster.officer_ids:
                    _send(game, state, target, commander, game._march_ids(state))
        return
    if target.owner != commander.faction_id or not _is_ruler(state, 'wei', CAO_CAO):
        return
    now = _date(state)
    if CAI_SENT not in receipts and now <= SEPTEMBER:
        officer = state.officers.get(game.catalog.ids.get(CAI_YANG))
        if officer and officer.alive and officer.faction_id == 'wei' and _send(game, state, target, officer, unavailable):
            receipts[CAI_SENT] = state.turn
    elif CAI_DEFEATED in receipts and CAO_EXPEDITION not in receipts and SEPTEMBER <= now <= (201, 12):
        cao = state.officers[game.catalog.ids[CAO_CAO]]
        if _send(game, state, target, cao, unavailable, companions=True):
            _record(game, state, receipts, CAO_EXPEDITION, (RUNAN,))


def _send(game, state, target, commander, unavailable, *, companions=False):
    owner, ident = commander.faction_id, commander.runtime_id
    used = state.extension['officer_actions']
    if (ident in unavailable or commander.health <= 0 or used.get(str(ident)) == state.turn
            or owner in state.extension['pending_succession']):
        return False
    home = next((city for city in state.cities.values()
                 if city.owner == owner and ident in city.roster.officer_ids), None)
    if home is None or home.id == target.id:
        return False
    from .officers import ref_sort_key
    escorts = sorted((i for i in home.roster.officer_ids if companions and i != ident and i not in unavailable
                      and state.officers[i].alive and state.officers[i].health > 0 and state.officers[i].troops
                      and used.get(str(i)) != state.turn),
                     key=lambda i: (-state.officers[i].troops, ref_sort_key(i)))
    if target.owner == owner:
        return _send_party(game, state, home, target, [ident, *escorts], 'transfer')
    neighbors = {c.id for c in state.cities.values() if c.owner == owner and target.id in game._neighbors(c.id, state)}
    if home.id not in neighbors:
        if not command_books.can_spend(state, owner, 'transfer'):
            return False
        destinations = []
        for key in neighbors:
            staging = state.cities[key]
            if staging.owner != owner or game._city_occupancy(state, staging) >= game.catalog.rules.city_officer_capacity:
                continue
            route = game._travel_path(state, home.id, key, owner, 'fastest')
            if route:
                destinations.append((route['days'], key))
        if destinations:
            _send_party(game, state, home, state.cities[min(destinations)[1]], [ident, *escorts], 'transfer')
        return False
    if commander.person_id == CAO_CAO and companions and not escorts:
        # Bring a real detachment to the ruler rather than creating an escort.
        donors = []
        for city in state.cities.values():
            if city.owner != owner or city.id == home.id:
                continue
            ids = [i for i in city.roster.officer_ids if i not in unavailable
                   and state.officers[i].troops and state.officers[i].health > 0 and used.get(str(i)) != state.turn]
            if ids and (route := game._travel_path(state, city.id, home.id, owner)):
                donors.append((route['days'], city.id, ids))
        if not any(m['owner'] == owner and m['kind'] == 'transfer' and m['target'] == home.id
                   for m in state.extension['travel']['marches']):
            for _, key, ids in sorted(donors):
                if _send_party(game, state, state.cities[key], home, ids[:2], 'transfer'):
                    break
        return False
    if not command_books.can_spend(state, owner, 'depart'):
        return False
    joint = game._allied_attack_info(state, target, owner)
    if joint and not joint['remaining']:
        return False
    troops, reserves = commander.troops, home.reserves
    if not troops:
        if not reserves:
            return False
        commander.troops = min(LOCAL_RECRUITS, reserves)
        home.reserves -= commander.troops
    party = [ident, *escorts]
    if joint:
        party = party[:joint['remaining']]
    if _send_party(game, state, home, target, party, 'attack'):
        return True
    commander.troops, home.reserves = troops, reserves
    return False


def _send_party(game, state, home, target, party, kind):
    limit = game.catalog.rules.battle_officers_per_side
    if kind == 'transfer':
        limit = min(limit, game.catalog.rules.city_officer_capacity - game._city_occupancy(state, target))
    minimum = 2 if kind == 'attack' and state.officers[party[0]].person_id == CAO_CAO else 1
    for count in range(min(len(party), limit), minimum - 1, -1):
        try:
            game._queue_march(state, home, target, party[:count], kind, 'fastest')
        except GameError:
            continue
        if home.owner != state.player:
            game._report_ai(state, home, kind, target.id)
        return True
    return False


def join_on_arrival(game, state, target, columns, *, battle_slots=0):
    """Only a completed Liu Bei column can trigger either local enlistment."""
    if target.id != RUNAN or game.catalog.data['id'] != SCENARIO:
        return None
    from .historical_campaigns import RECEIPTS, _record

    receipts = state.extension.get(RECEIPTS, {})
    if UPRISING not in receipts or SECOND_JOIN in receipts:
        return None
    commander = _commander(game, state)
    if commander is None or target.owner not in ('wei', commander.faction_id):
        return None
    owner, ident = commander.faction_id, commander.runtime_id
    column = next((row for row in columns if row['owner'] == owner and row['quote']['path'][0] != RUNAN
                   and ident in row['officers']), None)
    joined_turn = receipts.get(FIRST_JOIN)
    if (column is None or (FIRST_ORDER if joined_turn is None else SECOND_ORDER) not in receipts
            or joined_turn is not None and state.turn <= joined_turn):
        return None
    kind, person = (FIRST_JOIN, LIU_PI) if joined_turn is None else (SECOND_JOIN, GONG_DU)
    officer = _local_officer(game, state, target, person)
    muster = target if target.owner == owner else state.cities[column['source']]
    if (officer is None or muster.owner != owner
            or game._city_occupancy(state, muster) >= game.catalog.rules.city_officer_capacity):
        return None
    recruit = officer.runtime_id
    if officer.faction_id == 'wei':
        target.roster.officer_ids.remove(recruit)
    else:
        del state.extension['free_locations'][str(recruit)]
    officer.faction_id = owner
    officer.loyalty = recruitment_loyalty(commander.profile.virtue, officer.loyalty)
    previous = officer.troops
    officer.troops = max(previous, LOCAL_RECRUITS)
    state.soldiers['recruited'] += officer.troops - previous
    muster.roster.officer_ids.append(recruit)
    state.extension['officer_actions'][str(recruit)] = state.turn
    officer_relations.apply(game, state, recruit)
    deployed = battle_slots > 0
    _record(game, state, receipts, kind, (RUNAN,), details=dict(troops=officer.troops, deployed=deployed))
    return (recruit, muster.id) if deployed else None


def settle_repulse(game, state, battle):
    from .historical_campaigns import RECEIPTS, _record
    receipts = state.extension.get(RECEIPTS, {})
    if (game.catalog.data['id'] != SCENARIO or battle['target'] != RUNAN or FIRST_JOIN not in receipts
            or REPULSE in receipts or SECOND_JOIN in receipts):
        return
    if battle['attacker'] == 'wei' and battle['outcome'] == 'victory':
        wei, expedition = 'attackers', 'defenders'
    elif battle['defender'] == 'wei' and battle['outcome'] in ('defeat', 'retreat'):
        wei, expedition = 'defenders', 'attackers'
    else:
        return
    if (any(u['id'] == game.catalog.ids.get(CAO_REN) for u in battle[wei])
            and any(u['id'] == game.catalog.ids.get(LIU_BEI) for u in battle[expedition])):
        _record(game, state, receipts, REPULSE, (RUNAN,))


def settle_cai_defeat(game, state, battle):
    if (game.catalog.data['id'] != SCENARIO or battle['target'] != RUNAN
            or battle['attacker'] != 'wei' or battle['outcome'] != 'defeat'):
        return
    from .dated_events import _retire
    from .historical_campaigns import RECEIPTS, _record

    receipts = state.extension.get(RECEIPTS, {})
    if CAI_SENT not in receipts or CAI_DEFEATED in receipts:
        return
    cai = game.catalog.ids[CAI_YANG]
    officer = state.officers.get(cai)
    target = state.cities[RUNAN]
    leader = _commander(game, state, fit=False)
    if (officer and officer.alive and officer.faction_id == 'wei'
            and any(unit['id'] == cai for unit in battle['attackers'])
            and leader and target.owner == leader.faction_id == battle['defender']):
        _retire(game, state, CAI_YANG)
        _record(game, state, receipts, CAI_DEFEATED, (RUNAN,))


def refuge_leader(game, state, battle):
    """Identify the beneficiary of this particular personal expedition."""
    if (game.catalog.data['id'] != SCENARIO or battle['target'] != RUNAN
            or battle['attacker'] != 'wei'):
        return None
    from .historical_campaigns import RECEIPTS

    receipts = state.extension.get(RECEIPTS, {})
    if CAO_EXPEDITION not in receipts or REFUGE in receipts or PENDING in receipts:
        return None
    cao = game.catalog.ids[CAO_CAO]
    if not any(unit['id'] == cao for unit in battle['attackers']) or not _is_ruler(state, 'wei', CAO_CAO):
        return None
    target = state.cities[RUNAN]
    refuge = state.cities.get(REFUGE_CITY)
    leader = _commander(game, state, fit=False)
    if (leader is None or leader.faction_id != target.owner or refuge is None
            or refuge.owner != 'liu_biao' or not _is_ruler(state, 'liu_biao', LIU_BIAO)):
        return None
    if leader.faction_id == 'yuan_shao' and 'shu' not in state.extension['ended_factions']:
        return None
    return leader


def refuge_plan(game, state, battle):
    leader = refuge_leader(game, state, battle)
    return _grant_plan(game, state, leader, state.cities[RUNAN]) if leader else None


def refuge_route(game, state, owner, officers=()):
    """The historical evacuation has safe passage to Yiyang, even if Xiangyang fell."""
    quote = game._travel_path(state, RUNAN, REFUGE_CITY, owner, officers=officers)
    if quote:
        return quote
    from copy import copy
    transit = copy(state)
    transit.cities = {key: copy(city) for key, city in state.cities.items()}
    for city in transit.cities.values():
        city.owner = owner
    return game._travel_path(transit, RUNAN, REFUGE_CITY, owner, officers=officers)


def _receivers(game, state, origin, owner, exclude):
    from . import winter_travel
    options = []
    for city in state.cities.values():
        if city.owner != owner or city.id in exclude:
            continue
        if city.id == origin:
            options.append((0, city.id))
        elif quote := game._travel_path(state, origin, city.id, owner):
            options.append((winter_travel.quote_days(game, state, quote), city.id))
    return [key for _, key in sorted(options)]


def _grant_plan(game, state, leader, target=None):
    refuge = state.cities[REFUGE_CITY]
    receivers = _receivers(game, state, refuge.id, 'liu_biao', {refuge.id})
    if not any(game._city_occupancy(state, state.cities[k]) < game.catalog.rules.city_officer_capacity for k in receivers):
        return None
    if target and not refuge_route(game, state, 'liu_biao'):
        return None
    marching = game._march_ids(state)
    marches = state.extension['travel']['marches']
    if leader.faction_id != 'shu' and leader.runtime_id in marching:
        return None
    # Reserve one receiving roster for each deployed column. The soldiers
    # remain on their existing route; only their place of muster changes.
    room = {c.id: game.catalog.rules.city_officer_capacity - game._city_occupancy(state, c)
            for c in state.cities.values() if c.owner == 'liu_biao' and c.id != refuge.id}
    groups = [(m['target'], list(m['officers'])) for m in marches if m['source'] == refuge.id]
    deployed = {i for _, ids in groups for i in ids}
    from . import battle_reinforcements
    relief = state.extension.get(battle_reinforcements.RETURNS, ())
    pending = battle_reinforcements._pending(state.battle) if state.battle else ()
    for row in (*relief, *pending):
        if row['source'] == refuge.id:
            groups.append((refuge.id, list(row['officers'])))
            deployed.update(row['officers'])
    groups.extend((refuge.id, [i]) for i in refuge.roster.officer_ids if i not in deployed)
    destinations, routes = {}, {refuge.id: receivers}
    for origin, ids in groups:
        if origin not in routes:
            routes[origin] = _receivers(game, state, origin, 'liu_biao', {refuge.id})
        city = next((key for key in routes[origin] if room[key] >= len(ids)), None)
        if city is None:
            return None
        room[city] -= len(ids)
        destinations.update(dict.fromkeys(ids, city))
    gong = game.catalog.ids[GONG_DU]
    members = [i for i in target.roster.officer_ids if i != gong] if target else []
    if leader.faction_id == 'yuan_shao':
        opening = game.catalog.data['initial_owners']
        retainers = {game.catalog.ids[row['person_id']] for row in game.catalog.data['initial_officers']
                     if opening[row['city']] == 'shu'}
        members = [i for i in members if i in retainers | {leader.runtime_id, game.catalog.ids[LIU_PI]}]
        # Foreign columns cannot change allegiance halfway along an order.
        members = [i for i in members if i not in marching]
    if len(members) + int(leader.faction_id != 'shu' and leader.runtime_id not in members) > game.catalog.rules.city_officer_capacity:
        return None
    return leader.runtime_id, members, destinations


def _register_home(ident, destination, old):
    if old.id != destination.id:
        transfer_officers(old.roster, destination.roster, [ident])


def settle_refuge(game, state, plan):
    from . import battle_reinforcements, diplomacy
    from .dated_events import _retire
    from .historical_campaigns import RECEIPTS, _record

    ruler, members, destinations = plan
    target, refuge = (state.cities[key] for key in (RUNAN, REFUGE_CITY))
    gong = state.officers.get(game.catalog.ids[GONG_DU])
    dispersed = gong.troops if gong and gong.alive and gong.faction_id in ('shu', 'yuan_shao') else 0
    if gong and gong.alive and gong.faction_id in ('shu', 'yuan_shao'):
        state.soldiers['lost'] += dispersed
        gong.troops = 0
        _retire(game, state, GONG_DU)
    away = game._march_ids(state)
    for ident, city in destinations.items():
        _register_home(ident, state.cities[city], refuge)
    for row in state.extension['travel']['marches']:
        if row['source'] == refuge.id and row['owner'] == 'liu_biao':
            row['source'] = destinations[row['officers'][0]]
        elif (row['source'] == target.id and row['owner'] == 'shu'
              and all(i in members or not state.officers[i].alive for i in row['officers'])):
            row['source'] = refuge.id
    for row in state.extension.get(battle_reinforcements.RETURNS, ()):
        if row['source'] == refuge.id and row['owner'] == 'liu_biao':
            row['runan_home'] = destinations[row['officers'][0]]
    transfer_officers(target.roster, refuge.roster, members)
    leader = state.officers[ruler]
    if ruler not in members and leader.faction_id != 'shu':
        old = next((c for c in state.cities.values() if ruler in c.roster.officer_ids), None)
        if old:
            _register_home(ruler, refuge, old)
        else:
            state.extension['free_locations'].pop(str(ruler), None)
            refuge.roster.officer_ids.append(ruler)
    refuge.owner = 'shu'
    if ruler not in refuge.roster.officer_ids:
        state.extension[SOUTHWARD] = True
    ended = state.extension['ended_factions']
    if 'shu' in ended:
        ended.remove('shu')
    for ident in members:
        state.officers[ident].faction_id = 'shu'
        state.extension['officer_actions'][str(ident)] = state.turn
    leader.faction_id = 'shu'
    state.extension['leaders']['shu'] = ruler
    leader.loyalty = 100
    officer_relations.apply_faction(game, state, 'shu')
    diplomacy.reconcile_treaty(state, 'shu', 'liu_biao', duration=36)
    receipts = state.extension[RECEIPTS]
    _record(game, state, receipts, REFUGE, CITIES[REFUGE], details=dict(dispersed=dispersed))
    return [i for i in members if i not in away]


def complete_deferred_grant(game, state, receipts):
    refuge = state.cities.get(REFUGE_CITY)
    leader = state.officers.get(game.catalog.ids[LIU_BEI])
    if (refuge and refuge.owner == 'liu_biao' and _is_ruler(state, 'liu_biao', LIU_BIAO)
            and leader and leader.alive and leader.faction_id in (None, 'shu', 'yuan_shao')
            and (leader.faction_id == 'shu' or 'shu' in state.extension['ended_factions'])
            and str(leader.runtime_id) not in state.extension.get('diplomacy', {}).get('prisoners', {})):
        plan = _grant_plan(game, state, leader)
        if plan is not None:
            settle_refuge(game, state, plan)
            game._prune_marches(state)
            game._reconcile_factions(state)


def displaced(state, owner, origin):
    return (REFUGE in state.extension.get('historical_campaigns', {})
            and (owner, origin) in (('liu_biao', REFUGE_CITY), ('shu', RUNAN)))


def valid_receipt(catalog, kind, turn, date, receipts):
    if catalog.data['id'] != SCENARIO or RUNAN not in catalog.map_cities:
        return False
    if kind == PENDING:
        return CAO_EXPEDITION in receipts and receipts[CAO_EXPEDITION] < turn
    if kind == CAI_SENT:
        second = receipts.get(SECOND_JOIN)
        return type(second) is int and second <= turn and date <= SEPTEMBER and CAI_YANG in catalog.ids
    if (any(city not in catalog.map_cities for city in CITIES[kind])
            or any(faction not in catalog.factions for faction in FACTIONS[kind])
            or any(person not in catalog.ids for person in PEOPLE[kind])):
        return False
    if kind == UPRISING:
        return date == JULY
    uprising = receipts.get(UPRISING)
    if type(uprising) is not int or uprising > turn or date < JULY:
        return False
    if kind == FIRST_ORDER:
        return True
    if kind == FIRST_JOIN:
        return FIRST_ORDER not in receipts or receipts[FIRST_ORDER] <= turn
    if kind == REPULSE:
        return FIRST_JOIN in receipts and receipts[FIRST_JOIN] <= turn
    if kind == SECOND_ORDER:
        return REPULSE in receipts and receipts[REPULSE] < turn
    if kind == SECOND_JOIN and SECOND_ORDER in receipts and receipts[SECOND_ORDER] > turn:
        return False
    parents = {SECOND_JOIN: FIRST_JOIN, CAI_DEFEATED: CAI_SENT,
               CAO_EXPEDITION: CAI_DEFEATED, REFUGE: CAO_EXPEDITION}
    parent = receipts.get(parents[kind])
    if type(parent) is not int or not uprising <= parent <= turn:
        return False
    if kind == CAO_EXPEDITION:
        return SEPTEMBER <= date <= (201, 12)
    return parent < turn


def valid_details(kind, details):
    if kind == REFUGE:
        return (set(details) == REFUGE_DETAILS and type(details['dispersed']) is int
                and 0 <= details['dispersed'] <= OFFICER_TROOP_CAP)
    if kind not in (FIRST_JOIN, SECOND_JOIN):
        return details == {}
    return (set(details) == JOIN_DETAILS and type(details['troops']) is int
            and LOCAL_RECRUITS <= details['troops'] <= OFFICER_TROOP_CAP
            and type(details['deployed']) is bool)
