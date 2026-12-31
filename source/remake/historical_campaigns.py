"""Conditional historical campaigns and diplomacy."""

from functools import cache
from . import grain_rotation
from math import dist

from . import public_granary, history_arc
from .errors import GameError
from .officers import recruitment_loyalty, transfer_officers
from . import grain_units, capital_openings, city_development, command_books, facilities, officer_relations, treasures, runan_campaign
from .historical_chapters import (
    XIPING_REVOLT, QU_YAN,
    CHAPTERS, DONG_ZHUO_RELOCATION, FRONTIER_SORTIES, JIUZHEN_REVOLT, WU_FUNAN, LONGYOU_CITIES, LONGYOU_GOVERNOR, LONGYOU_JOINERS, LONGYOU_RESPONSE, WUHUAN_EXPEDITION,
)

GUANDU = 'historical_guandu'
ALLIANCE = 'historical_sun_liu_alliance'
SOUTH = 'historical_cao_southern_campaign'
MARRIAGE = 'historical_sun_liu_marriage'
TONGGUAN = 'historical_tongguan'
YILING = 'historical_yiling'
XIANG_BOUNDARY = 'historical_xiang_river_boundary'
HEFEI = 'historical_hefei'
HEFEI_DEFENSE = 'historical_hefei_defense'
HANZHONG_PREPARATION = 'historical_hanzhong_preparation'
HANZHONG = 'historical_hanzhong'
DINGJUN = 'historical_dingjun'
NANZHONG = 'historical_nanzhong'
LIAODONG = 'historical_liaodong'
ALLIANCE_ENDED = 'historical_sun_liu_alliance_ended'
ALLIANCE_CONTINUING = 'sun_liu_continuing_alliance'
RECEIPTS = 'historical_campaigns'
DONG_ZHUO_RELOCATION_DETAILS = frozenset(('moved', 'lost', 'town_before', 'town_after',
                                         'damage_before', 'damage_after', 'loot', 'troops_to_reserves'))
_RELOCATION_LOOT = {'gold': 50_000, 'grain': 100_000, 'treasure': 99}
_RELOCATION_STOCKS = {
    'gold': facilities.LIMIT,
    'grain': facilities.LIMIT,
    'population': city_development.LIMITS['population'],
    'reserves': facilities.LIMIT,
}

LEADERS = {
    'wei': 'san14-candidate-0521',     # Cao Cao
    'yuan_shao': 'san14-candidate-0035',
    'shu': 'san14-candidate-0952',     # Liu Bei
    'wu': 'san14-candidate-0553',      # Sun Quan
    'ma_teng': 'san14-candidate-0769', # Ma Chao in 211
    'han_sui': 'san14-candidate-0166',
}
LIU_SHAN = 'san14-candidate-0945'
CAO_RUI = 'san14-candidate-0501'
MENG_HUO = 'san14-candidate-0845'
GONGSUN_YUAN = 'san14-candidate-0262'
ZHANG_LIAO = 'san14-candidate-0663'
LADY_SUN = 'san14-candidate-0565'
FA_ZHENG = 'san14-candidate-0827'
HUANG_ZHONG = 'san14-candidate-0271'
XIAHOU_YUAN = 'san14-candidate-0114'
ZHUGE_LIANG = 'san14-candidate-0440'
SIMA_YI = 'san14-candidate-0344'
SUN_LIU = ('wu', 'shu')
GUANZHONG_COALITION = ('ma_teng', 'han_sui')
JINGZHOU_OPENING = 'mainland219-07'
JINGZHOU_RUPTURE = (219, 10)
JINGZHOU_FRONT = (('nanjun', 'yidu', 'badong'), ('jiangxia', 'nanjun', 'yidu'))
SOUTHERN_FRONT = (('nanjun', 'wei'), ('jiangxia', 'shu'), ('wujun', 'wu'))
SOUTH_PRIORITY_UNTIL = (209, 3)
YILING_FRONT = (('badong', 'shu'), ('yidu', 'wu'), ('nanjun', 'wu'))
HANZHONG_HOLDINGS = (('hanzhong', 'wei'),)
RULES = {
    # White Horse is represented by the Dong commandery node on this map.
    GUANDU: ((200, 2), (200, 10), ('yuan_shao', 'wei'),
             (('wei', 'yuan_shao'), ('dongjun', 'wei'), ('yingchuan', 'wei'))),
    ALLIANCE: ((208, 10), (208, 12), (*SUN_LIU, 'wei'), SOUTHERN_FRONT),
    SOUTH: ((208, 12), (208, 12), ('wei', *SUN_LIU), SOUTHERN_FRONT),
    MARRIAGE: ((209, 12), (209, 12), ('shu', 'wu'), ()),
    TONGGUAN: ((211, 7), (211, 9), ('wei', *GUANZHONG_COALITION),
               (('hongnong', 'wei'), ('jingzhao', 'wei'), ('fengyi', 'ma_teng'),
                ('fufeng', 'ma_teng'), ('jincheng', 'han_sui'))),
    YILING: ((221, 7), (222, 6), ('shu', 'wu'), YILING_FRONT),
    XIANG_BOUNDARY: ((215, 8), (215, 10), ('shu', 'wu'),
                     (('nanjun', 'shu'), ('lingling', 'shu'), ('wuling', 'shu'),
                      ('jiangxia', 'wu'), ('changsha', 'wu'), ('guiyang', 'wu'))),
    HEFEI: ((215, 8), (215, 10), ('wu', 'wei'), (('hefei', 'wei'),)),
    HANZHONG_PREPARATION: ((217, 7), (217, 12), ('shu', 'wei'), HANZHONG_HOLDINGS),
    HANZHONG: ((218, 1), (219, 5), ('shu', 'wei'), HANZHONG_HOLDINGS),
    NANZHONG: ((225, 3), (225, 9), ('shu', 'nanman'),
               (('jianning', 'nanman'), ('zangke', 'nanman'))),
    LIAODONG: ((238, 1), (238, 8), ('wei', 'gongsun'),
               (('liaoxi', 'wei'), ('liaodong', 'gongsun'))),
    **{kind: (row.start, row.end, tuple(owner for owner, _ in row.leaders), row.holdings)
       for kind, row in CHAPTERS.items()},
}
RULE_LEADERS = {
    NANZHONG: (LIU_SHAN, MENG_HUO),
    LIAODONG: (CAO_RUI, GONGSUN_YUAN),
    **{kind: tuple(person for _, person in row.leaders) for kind, row in CHAPTERS.items()},
}
REQUIRED_OFFICERS = {
    HEFEI: ((ZHANG_LIAO, 'wei'),),
    HANZHONG_PREPARATION: ((FA_ZHENG, 'shu'),),
    NANZHONG: ((ZHUGE_LIANG, 'shu'),),
    LIAODONG: ((SIMA_YI, 'wei'),),
    **{kind: row.officers for kind, row in CHAPTERS.items()},
}
# The first side is the attacking faction. A connected, still-held approach
# is enough to start the event, even if another approach changed hands.
FRONTS = {
    HEFEI: (('danyang', 'lujiang'), ('hefei',)),
    HANZHONG_PREPARATION: (('zitong', 'baxi', 'jiameng'), ('hanzhong',)),
    HANZHONG: (('zitong', 'baxi', 'jiameng'), ('hanzhong',)),
    NANZHONG: (('zhuti', 'yuexi', 'yongchang', 'fuling', 'bajun'), ('jianning', 'zangke', 'yunnan')),
    LIAODONG: (('liaoxi',), ('liaodong',)),
    **{kind: (row.approaches, row.targets) for kind, row in CHAPTERS.items() if row.targets},
}
FRONT_PRIORITIES = (HEFEI, HANZHONG, NANZHONG, LIAODONG,
                    *(kind for kind, row in CHAPTERS.items() if row.targets))
FIRST_EVENT_YEAR = min(start[0] for start, _, _, _ in RULES.values())
LAST_EVENT_YEAR = max(end[0] for _, end, _, _ in RULES.values())
BATTLE_STAGES = {
    HEFEI_DEFENSE: (HEFEI, RULES[HEFEI][:2], 'hefei', None, ZHANG_LIAO),
    DINGJUN: (HANZHONG, ((219, 1), (219, 5)), 'hanzhong', HUANG_ZHONG, XIAHOU_YUAN),
}
EVENT_FACTIONS = {kind: factions[:2] if kind == ALLIANCE else factions
                  for kind, (_, _, factions, _) in RULES.items()}
EVENT_FACTIONS[XIPING_REVOLT] = ('wei',)
EVENT_FACTIONS[ALLIANCE_ENDED] = SUN_LIU
EVENT_FACTIONS[HEFEI_DEFENSE] = ('wei', 'wu')
EVENT_FACTIONS[DINGJUN] = ('shu', 'wei')
EVENT_FACTIONS.update(runan_campaign.FACTIONS)
EVENT_CITIES = {
    GUANDU: ('dongjun', 'wei', 'yingchuan'),
    **runan_campaign.CITIES,
    ALLIANCE: ('jiangxia', 'wujun'),
    SOUTH: ('nanjun', 'jiangxia', 'wujun'),
    TONGGUAN: ('hongnong', 'fengyi', 'jingzhao', 'fufeng', 'jincheng'),
    YILING: ('badong', 'yidu', 'nanjun'),
    XIANG_BOUNDARY: ('nanjun', 'changsha', 'lingling'),
    HEFEI: ('danyang', 'lujiang', 'hefei'),
    HEFEI_DEFENSE: ('hefei',),
    HANZHONG_PREPARATION: ('zitong', 'baxi', 'hanzhong'),
    HANZHONG: ('zitong', 'baxi', 'hanzhong'),
    DINGJUN: ('hanzhong',),
    NANZHONG: ('jianning', 'zangke', 'yunnan'),
    LIAODONG: ('liaoxi', 'liaodong'),
    **{kind: row.cities for kind, row in CHAPTERS.items()},
}
EVENT_PEOPLE = {
    **runan_campaign.PEOPLE,
    MARRIAGE: (LEADERS['shu'], LADY_SUN, LEADERS['wu']),
    HEFEI: (LEADERS['wu'], LEADERS['wei'], ZHANG_LIAO),
    HEFEI_DEFENSE: (ZHANG_LIAO, LEADERS['wu']),
    HANZHONG_PREPARATION: (LEADERS['shu'], LEADERS['wei'], FA_ZHENG),
    DINGJUN: (HUANG_ZHONG, XIAHOU_YUAN),
    NANZHONG: (ZHUGE_LIANG, MENG_HUO),
    LIAODONG: (CAO_RUI, SIMA_YI, GONGSUN_YUAN),
    **{kind: row.people for kind, row in CHAPTERS.items()},
}
NOTES = {
    **runan_campaign.NOTES,
    GUANDU: '袁绍与曹操在黄河沿线开战。双方依战局安排出征。',
    ALLIANCE: '孙权与刘备结盟抗曹，同盟期间两方不得相互出征。',
    SOUTH: '曹军以江陵为南下据点，战斗按实际行军和接敌结算。',
    MARRIAGE: '刘备与孙夫人联姻，孙尚香转属刘备。',
    TONGGUAN: '曹操西征，马超、韩遂在关中联合抗曹。',
    YILING: '刘备准备东征，战事由实际行军和交战决定。',
    ALLIANCE_ENDED: '荆州局势生变，孙刘同盟解除。',
    XIANG_BOUNDARY: '孫劉以湘水為界，重修盟好。既有荊州城池歸屬獲雙方確認。',
    HEFEI: '孙权准备进兵合淝，诸军筹粮待发。',
    HEFEI_DEFENSE: '吴军抵达合肥，张辽随守军迎战。',
    HANZHONG_PREPARATION: '法正向刘备献策，蜀军筹备争夺汉中。',
    HANZHONG: '刘备筹划进兵汉中，魏军据守汉中。',
    DINGJUN: '黄忠和夏侯渊在汉中战场交锋。',
    NANZHONG: '诸葛亮与孟获在南中对峙，战事由实际交战决定。',
    LIAODONG: '曹叡下诏讨辽东，司马懿所在的魏军准备进兵襄平。',
    **{kind: row.note for kind, row in CHAPTERS.items()},
}


for _kind, _story in history_arc.STORIES.items():
    EVENT_FACTIONS[_kind] = tuple(dict.fromkeys(side for _,side in _story.seats))
    EVENT_CITIES[_kind] = tuple(c for c,_ in _story.seats)
    EVENT_PEOPLE[_kind] = tuple(p for p,_,_ in _story.cast)


def _date(state):
    return state.year, state.month


def _historical(catalog):
    return (catalog.data.get('main_scenario') or {}).get('group') != 'if'


def _holds(state, holdings):
    return all(city in state.cities and state.cities[city].owner == owner
               for city, owner in holdings)


def _leader_ids(factions, kind=None):
    return RULE_LEADERS[kind] if kind in RULE_LEADERS else tuple(LEADERS[owner] for owner in factions)


def _event_people(kind):
    return EVENT_PEOPLE[kind] if kind in EVENT_PEOPLE else _leader_ids(EVENT_FACTIONS[kind])


def _has_leaders(state, factions, kind=None):
    leaders = state.extension['leaders']
    for owner, person_id in zip(factions, _leader_ids(factions, kind)):
        officer = state.officers.get(leaders.get(owner))
        if (officer is None or not officer.alive or officer.faction_id != owner
                or officer.person_id != person_id):
            return False
    return True


def _in_service(game, state, kind):
    for person, faction in REQUIRED_OFFICERS.get(kind, ()):
        officer = state.officers.get(game.catalog.ids.get(person))
        if officer is None or not officer.alive or officer.faction_id != faction:
            return False
    return True


def southern_mission_ready(game, state):
    # Use the same office, territorial and ruler requirements as Lü Dai's chronicle.
    _, _, factions, holdings = RULES[WU_FUNAN]
    return (_historical(game.catalog) and _holds(state, holdings)
            and _has_leaders(state, factions, WU_FUNAN) and _in_service(game, state, WU_FUNAN))


def _front_open(game, state, kind):
    if kind not in FRONTS:
        return True
    approaches, targets = FRONTS[kind]
    # Xiapi has a campaign objective but no legal approach at its opening.
    if not approaches:
        return True
    attacker, defender = EVENT_FACTIONS[kind][:2]
    enemy_cities = {city for city in targets if _holds(state, ((city, defender),))}
    return any(_holds(state, ((source, attacker),))
               and enemy_cities.intersection(game._neighbors(source, state)) for source in approaches)


def _jingzhou_front(game, state):
    west, east = JINGZHOU_FRONT
    for source in west:
        if not _holds(state, ((source, 'shu'),)):
            continue
        neighbors = game._neighbors(source, state)
        for target in east:
            if target in neighbors and _holds(state, ((target, 'wu'),)):
                return source, target
    return ()


def _marriage_transfer(game, state):
    # Versioned campaigns take a single opening snapshot. No scripted wedding
    # or transfer can override a subsequent player or AI decision.
    if 'opening_version' in state.extension.get('households', {}):
        return ()
    if (state.phase != 'city' or not _alliance_active(state)
            or any(side in state.extension['pending_succession'] for side in SUN_LIU)):
        return ()
    ident = game.catalog.ids.get(LADY_SUN)
    officer = state.officers.get(ident)
    leader = state.extension['leaders']['shu']
    if (officer is None or not officer.alive or officer.faction_id != 'wu'
            or game._march_ids(state).intersection((ident, leader))):
        return ()
    source = next((city for city in state.cities.values()
                   if city.owner == 'wu' and ident in city.roster.officer_ids), None)
    target = next((city for city in state.cities.values()
                   if city.owner == 'shu' and leader in city.roster.officer_ids), None)
    if source is None or target is None or game._city_occupancy(state, target) >= game.catalog.rules.city_officer_capacity:
        return ()
    if 'households' in state.extension:
        from . import households
        if not households.historical(game,state,leader,ident,target.id,source.id):
            return ()
    transfer_officers(source.roster, target.roster, [ident])
    officer.faction_id = 'shu'
    return source.id, target.id


def hold_longyou_garrison(game, state, city):
    # Keep the three prefectures' AI garrisons in place for the imminent response.
    date = (state.year, state.month, state.day)
    if (city.id not in LONGYOU_CITIES or city.owner == state.player
            or not (227, 12, 21) <= date <= (228, 3, 21)):
        return False
    _, _, factions, holdings = RULES[LONGYOU_RESPONSE]
    return (_historical(game.catalog) and LONGYOU_RESPONSE not in state.extension.get(RECEIPTS, {})
            and not allied(state, 'wei', 'shu') and _holds(state, holdings)
            and _has_leaders(state, factions, LONGYOU_RESPONSE)
            and _in_service(game, state, LONGYOU_RESPONSE))


def _longyou_response(game, state):
    """Change administrations and admit only the eligible historical officers."""
    if state.phase != 'city' or allied(state, 'wei', 'shu'):
        return None
    cities = [state.cities[key] for key in LONGYOU_CITIES]
    stationed = {i: city for city in cities for i in city.roster.officer_ids}
    away = game._march_ids(state)
    if away.intersection(stationed):
        return None
    leaders = state.extension['leaders']
    free = state.extension['free_locations']
    willing = {}
    for pid in LONGYOU_JOINERS:
        ident = game.catalog.ids.get(pid)
        officer = state.officers.get(ident)
        if officer is None or not officer.alive or ident in leaders.values():
            continue
        if officer.faction_id == 'wei' and ident in stationed:
            willing[ident] = stationed[ident]
        elif officer.faction_id is None and free.get(str(ident)) in LONGYOU_CITIES:
            willing[ident] = state.cities[free[str(ident)]]

    coords = game.catalog.data['city_coordinates']
    homes = {city.id: city for city in state.cities.values()
             if city.owner == 'wei' and city.id not in LONGYOU_CITIES}
    room = {key: max(0, game.catalog.rules.city_officer_capacity - game._city_occupancy(state, city))
            for key, city in homes.items()}
    transfers = []
    for city in cities:
        unassigned = [ident for ident in city.roster.officer_ids if ident not in willing]
        for key in sorted(homes, key=lambda key: (dist(coords[city.id], coords[key]), key)):
            count = min(room[key], len(unassigned))
            if count:
                transfers.append((city, homes[key], unassigned[:count]))
                room[key] -= count
                del unassigned[:count]
            if not unassigned:
                break
        if unassigned:
            return None
    for city, home, officers in transfers:
        transfer_officers(city.roster, home.roster, officers)
    for city in cities:
        city.owner = 'shu'
        city.action_used = True
    joined = []
    virtue = state.officers[leaders['shu']].profile.virtue
    for ident, city in willing.items():
        officer = state.officers[ident]
        if ident not in stationed:
            if game._city_occupancy(state, city) >= game.catalog.rules.city_officer_capacity:
                continue
            city.roster.officer_ids.append(ident)
            del free[str(ident)]
        officer.faction_id = 'shu'
        officer.loyalty = recruitment_loyalty(virtue, officer.loyalty)
        officer_relations.apply(game, state, ident)
        state.extension['officer_actions'][str(ident)] = state.turn
        joined.append(officer.person_id)
    city_development.synchronize(game, state)
    return dict(joined=joined, governor_withdrew=game.catalog.ids.get(LONGYOU_GOVERNOR) in stationed)


def _longyou_people(kind, details):
    return [*_event_people(kind), *details['joined'],
            *([LONGYOU_GOVERNOR] if details['governor_withdrew'] else [])]


def _relocate_court(state, cities, *, game=None):
    source, target = (state.cities[city] for city in cities)
    development = state.extension['city_development']['cities']
    source_development = development[source.id]
    target_development = development[target.id]
    source_stock = dict(gold=source.gold, grain=source.grain, reserves=source.reserves,
                        population=source_development['population'])
    loot_gold = min(_RELOCATION_LOOT['gold'], max(0, facilities.LIMIT - target.gold))
    loot_grain = min(grain_units.amount(_RELOCATION_LOOT['grain']), public_granary.room(game, state, target))
    treasury = state.extension['treasury']
    loot_treasure = min(_RELOCATION_LOOT['treasure'],
                        treasures.CITY_CAP - treasures.count(state, target.id),
                        treasures.LIMIT - treasury['ledger']['found'])
    target_stock = dict(gold=target.gold + loot_gold, grain=target.grain + loot_grain, reserves=target.reserves,
                        population=target_development['population'])
    moved, lost = {}, {}
    for field, cap in _RELOCATION_STOCKS.items():
        if field == 'grain':
            cap = public_granary.capacity(game, state, target)
        room = max(0, cap - target_stock[field])
        moved[field], lost[field] = capital_openings.relocation_amounts(source_stock[field], room)
    treasures.credit(state, target.id, loot_treasure, reason='found')
    source.gold -= moved['gold'] + lost['gold']
    grain_rotation.move(state, source, target, moved['grain'])
    source.grain -= moved['grain'] + lost['grain']
    source_development['population'] -= moved['population'] + lost['population']
    target.gold += moved['gold'] + loot_gold
    target.grain += moved['grain']
    # The scripted discovery has no source in the public inventory.
    grain_rotation.crop(state, target, loot_grain)
    target.grain += loot_grain
    target_development['population'] += moved['population']
    source.reserves -= moved['reserves'] + lost['reserves']
    target.reserves += moved['reserves']
    state.soldiers['lost'] += lost['reserves']

    town = state.extension['facilities']['cities'][source.id]
    aftermath = capital_openings.LUOYANG_AFTER_FIRE
    for field in ('land', 'industry', 'governance'):
        source_development[field] = min(source_development[field], aftermath[field])
    town['preparedness'] = min(town['preparedness'], aftermath['preparedness'])
    details = dict(moved=moved, lost=lost,
                   loot=dict(gold=loot_gold, grain=loot_grain, treasure=loot_treasure),
                   town_before=town['town'], town_after=aftermath['town'],
                   damage_before=town['damage'], damage_after=aftermath['damage'])
    town.update(town=details['town_after'], damage=details['damage_after'])
    return details


def _record(game, state, receipts, kind, cities, *, details=None):
    if kind == DONG_ZHUO_RELOCATION:
        details = _relocate_court(state, cities, game=game)
    people = _longyou_people(kind, details) if kind == LONGYOU_RESPONSE else _event_people(kind)
    state.extension.setdefault(RECEIPTS, receipts)
    receipts[kind] = state.turn
    factions = EVENT_FACTIONS[kind]
    # Battle stages, preparations and the court relocation leave existing plans in place.
    if (kind not in BATTLE_STAGES and kind not in runan_campaign.PEOPLE
            and kind not in (HANZHONG_PREPARATION, DONG_ZHUO_RELOCATION, WU_FUNAN, JIUZHEN_REVOLT, XIPING_REVOLT)):
        for owner in factions:
            state.extension['ai_strategy'].pop(owner, None)
    game._emit_event(state, kind, city_ids=cities, factions=factions, audience='world',
                     person_ids=people, details=details)
    note = ('白狼山之戰已結束，曹軍控制柳城。'
            if kind == WUHUAN_EXPEDITION and _date(state) == (207, 9) else NOTES[kind])
    game._note(state, note)


def _frontier_ready(game, state, kind):
    source, target, defender, people, last_sortie = FRONTIER_SORTIES[kind]
    if (kind == WUHUAN_EXPEDITION and _date(state) == (207, 9)
            and game.catalog.data['id'] == 'mainland207-09'):
        return _holds(state, ((target, 'wei'),))
    commander = state.officers.get(game.catalog.ids.get(people[0]))
    return (_date(state) <= last_sortie and commander is not None and commander.alive
            and commander.faction_id == 'wei' and _holds(state, ((source, 'wei'), (target, defender)))
            and not allied(state, 'wei', defender) and target in game._neighbors(source, state))


def _active_sorties(game, state, owner):
    if owner != 'wei' or owner in state.extension['pending_succession']:
        return
    receipts = state.extension.get(RECEIPTS, {})
    for kind, (source, target, _, people, last_sortie) in FRONTIER_SORTIES.items():
        if (kind in receipts and _date(state) <= last_sortie
                and _frontier_ready(game, state, kind) and _has_leaders(state, EVENT_FACTIONS[kind], kind)):
            members = [game.catalog.ids.get(person) for person in people]
            present = [ident for ident in members if ident in state.officers and state.officers[ident].alive
                       and state.officers[ident].faction_id == owner]
            if members[0] in present:
                yield state.cities[source], state.cities[target], present


def reserved_sortie_targets(game, state, owner):
    """Hand the relevant front to the dated named expedition, not the generic planner."""
    targets = {target.id for _, target, _ in _active_sorties(game, state, owner)}
    if state.year == 200 and game.catalog.data['id'] == 'mainland200-01':
        from . import dated_events
        city = state.cities.get('hefei')
        if (state.year, state.month) < dated_events.HEFEI_DATE and city and (
                dated_events.hefei_vacant(game, state) or (city.owner == 'wu' and not city.roster.officer_ids
                and state.month <= 4)):
            targets.add('hefei')
    return targets


def dispatch_frontier_sorties(game, state):
    """Stage the serving historical officers through ordinary strategic orders."""
    runan_campaign.dispatch(game, state)
    marches = state.extension['travel']['marches']
    for staging, target, members in _active_sorties(game, state, 'wei'):
        if state.phase != 'ai' or any(row['owner'] == 'wei' and row['kind'] == 'attack'
                                      and row['target'] == target.id for row in marches):
            continue
        used = state.extension['officer_actions']
        unavailable = game._march_ids(state)
        waiting = any(row['owner'] == 'wei' and row['target'] == staging.id
                      and set(members).intersection(row['officers']) for row in marches)
        at_staging = []
        for ident in members:
            officer = state.officers[ident]
            if ident in unavailable or officer.health <= 0:
                continue
            if used.get(str(ident)) == state.turn:
                waiting |= ident in staging.roster.officer_ids
                continue
            if ident in staging.roster.officer_ids:
                at_staging.append(ident)
                continue
            home = next((city for city in state.cities.values() if city.owner == 'wei'
                         and ident in city.roster.officer_ids), None)
            if (home is None or not command_books.can_spend(state, 'wei', 'transfer')
                    or game._city_occupancy(state, staging) >= game.catalog.rules.city_officer_capacity):
                continue
            try:
                # The Liaodong road can cross hostile Guonei. Use the same
                # lawful multimodal search as an ordinary reinforcement.
                game._queue_march(state, home, staging, [ident], 'transfer', 'fastest')
            except GameError:
                continue
            waiting = True
        if (waiting or members[0] not in at_staging or
                not command_books.can_spend(state, 'wei', 'depart')):
            continue
        # The normal arrival rebalance can leave a named officer unarmed.
        # Share the expedition's existing escort so all staged officers can lead.
        troops = {ident: state.officers[ident].troops for ident in at_staging}
        reserves = staging.reserves
        if sum(troops.values()) + reserves < len(at_staging):
            continue
        for ident, strength in troops.items():
            if strength:
                continue
            if staging.reserves:
                staging.reserves -= 1
            else:
                donor = max(at_staging, key=lambda member: state.officers[member].troops)
                state.officers[donor].troops -= 1
            state.officers[ident].troops = 1
        try:
            game._queue_march(state, staging, target, at_staging, 'attack', 'land')
        except GameError:
            staging.reserves = reserves
            for ident, strength in troops.items():
                state.officers[ident].troops = strength



def process(game, state):
    if (state.phase not in ('city', 'arrivals') or not FIRST_EVENT_YEAR <= state.year <= LAST_EVENT_YEAR
            or not _historical(game.catalog)):
        return
    from . import diplomacy
    now = _date(state)
    receipts = state.extension.get(RECEIPTS, {})
    runan_campaign.process(game, state, receipts)
    if (not diplomacy.modern(state) and game.catalog.data['id'] == JINGZHOU_OPENING and (219, 7) <= now < JINGZHOU_RUPTURE
            and ALLIANCE_CONTINUING not in receipts and _has_leaders(state, SUN_LIU)
            and _jingzhou_front(game, state)):
        # This opening inherits the existing pact rather than reenacting 208.
        state.extension.setdefault(RECEIPTS, receipts)
        receipts[ALLIANCE_CONTINUING] = state.turn
        for owner in SUN_LIU:
            state.extension['ai_strategy'].pop(owner, None)
    if JINGZHOU_RUPTURE <= now <= RULES[YILING][1] and _alliance_active(state) and _has_leaders(state, SUN_LIU):
        if front := _jingzhou_front(game, state):
            _record(game, state, receipts, ALLIANCE_ENDED, front)
    for kind, (start, end, factions, holdings) in RULES.items():
        # Keep the original date/subjects for validating old chronicles only.
        # New campaigns announce the envoys once when the fleet sails.
        if kind == WU_FUNAN or kind in receipts or not start <= now <= end:
            continue
        if kind == XIPING_REVOLT:
            rebel = state.officers.get(game.catalog.ids.get(QU_YAN))
            if not rebel or not rebel.alive or rebel.faction_id is not None:
                continue
        if kind == SOUTH and ALLIANCE not in receipts:
            continue
        if kind == XIANG_BOUNDARY and (not diplomacy.modern(state) or state.turn == 1):
            continue
        if any(city not in state.cities for city in EVENT_CITIES.get(kind, ())):
            continue
        if (not _holds(state, holdings) or not _has_leaders(state, factions, kind)
                or not _in_service(game, state, kind) or not _front_open(game, state, kind)):
            continue
        details = _longyou_response(game, state) if kind == LONGYOU_RESPONSE else None
        if kind == LONGYOU_RESPONSE and details is None:
            continue
        if kind in FRONTIER_SORTIES and not _frontier_ready(game, state, kind):
            continue
        if kind == XIANG_BOUNDARY:
            diplomacy.reconcile_treaty(state, *SUN_LIU, duration=36)
        if kind == YILING and _alliance_active(state):
            _record(game, state, receipts, ALLIANCE_ENDED, ('badong', 'yidu'))
        cities = _marriage_transfer(game, state) if kind == MARRIAGE else EVENT_CITIES[kind]
        if cities:
            _record(game, state, receipts, kind, cities, details=details)


def process_battle(game, state):
    receipts = state.extension.get(RECEIPTS)
    if not receipts or state.phase != 'battle':
        return
    battle = state.battle
    for kind, (parent, (start, end), city, attacker, defender) in BATTLE_STAGES.items():
        if kind in receipts or parent not in receipts or not start <= _date(state) <= end:
            continue
        if (battle['target'] != city
                or (battle['attacker'], battle['defender']) != EVENT_FACTIONS[parent]):
            continue
        if not _has_leaders(state, EVENT_FACTIONS[parent], parent):
            continue
        attacking = {state.officers[unit['id']].person_id for unit in battle['attackers']}
        defending = {state.officers[unit['id']].person_id for unit in battle['defenders']}
        if (attacker is None or attacker in attacking) and defender in defending:
            _record(game, state, receipts, kind, (city,))


def _alliance_active(state):
    receipts = state.extension.get(RECEIPTS, {})
    if ALLIANCE_ENDED in receipts or not (ALLIANCE in receipts or ALLIANCE_CONTINUING in receipts):
        return False
    ended = state.extension['ended_factions']
    return all(faction not in ended for faction in (*SUN_LIU, 'wei'))


def _tongguan_active(state):
    return (TONGGUAN in state.extension.get(RECEIPTS, {}) and _date(state) <= RULES[TONGGUAN][1]
            and not any(owner in state.extension['ended_factions'] for owner in EVENT_FACTIONS[TONGGUAN]))


def historical_allied(state, first, second):
    if first == second:
        return False
    return ((first in SUN_LIU and second in SUN_LIU and _alliance_active(state))
            or (first in GUANZHONG_COALITION and second in GUANZHONG_COALITION and _tongguan_active(state)))


def alliances(state):
    if state is None:
        return []
    from . import diplomacy
    scripted = [list(pair) for pair in (SUN_LIU, GUANZHONG_COALITION) if historical_allied(state, *pair)]
    return scripted + [pair for pair in diplomacy.alliances(state) if not historical_allied(state, *pair)]


@cache
def _diplomacy():
    # Resolve the circular import once. Never memoize treaty decisions.
    from . import diplomacy
    return diplomacy


def allied(state, first, second):
    return historical_allied(state, first, second) or (first != second and _diplomacy().allied(state, first, second))


def attack_blocked(state, owner, other):
    from .dynamic_diplomacy import remaining
    return allied(state, owner, other) or bool(remaining(state, 'truce', owner, other))


def transit_allowed(state, owner, other):
    if other in {owner, 'neutral'} or allied(state, owner, other):
        return True
    from .dynamic_diplomacy import remaining
    return bool(remaining(state, 'passage', owner, other))


def transit_owners(state, owner):
    """One synchronous route query. Never retain this across orders.

    Only scripted partners, treaty signatories and coalition members can
    grant access. Recheck the usual predicate for expiry, ended factions,
    event receipts and permission changes, even during the same turn.
    """
    from . import defensive_coalitions, diplomacy
    candidates = set()
    for pair in (SUN_LIU, GUANZHONG_COALITION):
        if owner in pair:
            candidates.update(pair)
    for kind in ('treaties', 'passage'):
        for key in diplomacy._section(state, kind):
            a, _, b = key.partition('|')
            if a == owner:
                candidates.add(b)
            elif b == owner:
                candidates.add(a)
    for row in defensive_coalitions.campaigns(state).values():
        if owner in row['members']:
            candidates.update(row['members'])
    allowed = {owner, 'neutral'}
    allowed.update(f for f in candidates - allowed if transit_allowed(state, owner, f))
    return frozenset(allowed)


def _priority_event(state):
    receipts = state.extension.get(RECEIPTS, {})
    ended = state.extension.get('ended_factions', ())
    if GUANDU in receipts and _date(state) <= RULES[GUANDU][1] and not any(
            owner in ended for owner in EVENT_FACTIONS[GUANDU]):
        return GUANDU
    if SOUTH in receipts and _date(state) <= SOUTH_PRIORITY_UNTIL and _alliance_active(state):
        return SOUTH
    if _tongguan_active(state):
        return TONGGUAN
    if YILING in receipts and _date(state) <= RULES[YILING][1] and not any(
            owner in ended for owner in EVENT_FACTIONS[YILING]):
        return YILING
    if (LONGYOU_RESPONSE in receipts and (228, 1) <= _date(state) <= (228, 6)
            and not {'wei', 'shu'}.intersection(ended)):
        return LONGYOU_RESPONSE
    for kind in FRONT_PRIORITIES:
        if kind in receipts and _date(state) <= RULES[kind][1] and not any(
                owner in ended for owner in EVENT_FACTIONS[kind]):
            return kind
    for story in history_arc.BY_MONTH.get(state.year*12 + state.month-1, ()):
        event = story.kind
        if event not in receipts or event not in history_arc.CAMPAIGN_TARGETS:
            continue
        sides = EVENT_FACTIONS[event]
        if any(side in ended for side in sides) or attack_blocked(state, *sides):
            continue
        choices = history_arc.decisions(state)
        if (choices.get(event) == 'record' and
                (story.key != 'fleet' or choices.get(history_arc.kind('jiahq')) != 'diverge')):
            return event
    return None


def priority_factions(state):
    return _priority_owners(_priority_event(state))


def _priority_owners(event):
    if event in history_arc.CAMPAIGN_TARGETS:
        return ('shu',) if event == history_arc.kind('floodfan') else EVENT_FACTIONS[event][:1]
    if event in (SOUTH, YILING, *FRONT_PRIORITIES):
        return EVENT_FACTIONS[event][:1]
    if event == LONGYOU_RESPONSE:
        return ('wei',)
    return EVENT_FACTIONS.get(event, ())


def priority_fronts(state, borders):
    """Resolve the active campaign once for the current diplomatic proposals."""
    event = _priority_event(state)
    return {owner: _priority_targets(state, owner, borders[owner], event)[0]
            for owner in _priority_owners(event) if owner in borders}


def priority_targets(state, owner, targets):
    return _priority_targets(state, owner, targets, _priority_event(state))


def _priority_targets(state, owner, targets, event):
    if owner not in _priority_owners(event):
        return set(), None
    sides = EVENT_FACTIONS[event][:2] if event in FRONT_PRIORITIES else EVENT_FACTIONS[event]
    opponents = [faction for faction in sides
                 if faction != owner and not allied(state, owner, faction)]
    eligible = {key for key in targets if state.cities[key].owner in opponents}
    if event in history_arc.CAMPAIGN_TARGETS:
        front = history_arc.CAMPAIGN_TARGETS[event]
        # Open up the river first. A direct strike from Guangling remains a legal
        # ordinary order, but gains no campaign bonus before a foothold exists.
        if event == history_arc.kind('fleet') and not any(
                city in state.cities and state.cities[city].owner == owner for city in front[1:]):
            front = front[1:]
        eligible.intersection_update(front)
        return eligible, next((city for city in front if city in eligible), None)
    if event == LONGYOU_RESPONSE or event in FRONT_PRIORITIES:
        front = LONGYOU_CITIES if event == LONGYOU_RESPONSE else FRONTS[event][1]
        eligible.intersection_update(front)
        return eligible, next((city for city in front if city in eligible), None)
    if event == YILING:
        eligible &= {'yidu', 'nanjun'}
        # Let the army concentrate and resupply at Badong when it is too
        # weak to move on Yidu this turn.
        if 'yidu' in eligible:
            return {'yidu'}, 'yidu'
    first = 'jiangxia' if event == SOUTH else 'fengyi' if event == TONGGUAN and owner == 'wei' else None
    return eligible, first if first in eligible else None


def _turn_date(catalog, turn):
    month = catalog.data['start_year'] * 12 + catalog.data['start_month'] - 1 + (turn - 1) // 3
    year, offset = divmod(month, 12)
    return year, offset + 1


def validate_state(catalog, state):
    if RECEIPTS not in state.extension:
        return
    receipts = state.extension[RECEIPTS]
    if (not _historical(catalog) or not isinstance(receipts, dict)
            or not receipts or not set(receipts) <= {*EVENT_FACTIONS, ALLIANCE_CONTINUING, runan_campaign.CAI_SENT, runan_campaign.PENDING}):
        raise ValueError('Historical campaign receipts')
    for kind, turn in receipts.items():
        if type(turn) is not int or not 1 <= turn <= state.turn:
            raise ValueError('Historical campaign receipt turn')
        date = _turn_date(catalog, turn)
        if kind in history_arc.STORIES:
            continue
        if kind == ALLIANCE_CONTINUING:
            if (catalog.data['id'] != JINGZHOU_OPENING or not (219, 7) <= date < JINGZHOU_RUPTURE
                    or ALLIANCE in receipts or not set((*SUN_LIU, 'wei')) <= set(catalog.factions)):
                raise ValueError('Inherited Sun–Liu alliance receipt')
            continue
        if kind == ALLIANCE_ENDED:
            start_turn = receipts.get(ALLIANCE, receipts.get(ALLIANCE_CONTINUING))
            if (type(start_turn) is not int or start_turn >= turn
                    or not JINGZHOU_RUPTURE <= date <= RULES[YILING][1]):
                raise ValueError('Sun–Liu alliance dissolution receipt')
            continue
        if kind in BATTLE_STAGES:
            parent, (start, end), city, _, _ = BATTLE_STAGES[kind]
            parent_turn = receipts.get(parent)
            if (type(parent_turn) is not int or parent_turn > turn or not start <= date <= end
                    or city not in state.cities or any(person not in catalog.ids for person in _event_people(kind))):
                raise ValueError('Historical battle receipt')
            continue
        if kind in runan_campaign.PEOPLE or kind in (runan_campaign.CAI_SENT, runan_campaign.PENDING):
            if not runan_campaign.valid_receipt(catalog, kind, turn, date, receipts):
                raise ValueError('Runan campaign receipt')
            continue
        start, end, factions, holdings = RULES[kind]
        if (not start <= date <= end
                or not set(factions) <= set(catalog.factions)
                or any(city not in state.cities for city in EVENT_CITIES.get(kind, ()))
                or any(city not in state.cities for city, _ in holdings)
                or any(person not in catalog.ids for person in (*_leader_ids(factions, kind), *_event_people(kind)))):
            raise ValueError('Historical campaign receipt')
    history_arc.validate(catalog,state,receipts)
    if SOUTH in receipts and (ALLIANCE not in receipts or receipts[ALLIANCE] > receipts[SOUTH]):
        raise ValueError('Historical alliance must precede the southern campaign')
    if MARRIAGE in receipts and (ALLIANCE not in receipts or receipts[ALLIANCE] >= receipts[MARRIAGE]):
        raise ValueError('Historical alliance must precede the marriage')


def _valid_relocation_details(details):
    if details == {}:  # Older saves had a narrative-only event with the same receipt.
        return True
    optional = {'loot', 'troops_to_reserves'}
    if (not isinstance(details, dict)
            or details.keys() - optional != DONG_ZHUO_RELOCATION_DETAILS - optional):
        return False
    town_cap, damage_cap = facilities.RULES['town_cap'], facilities.RULES['damage_cap']
    if any(type(details[key]) is not int for key in ('town_before', 'town_after',
                                                    'damage_before', 'damage_after')):
        return False
    if not (1 <= details['town_before'] <= town_cap and details['town_after'] == 1
            and 0 <= details['damage_before'] <= damage_cap and details['damage_after'] == damage_cap):
        return False
    moved, lost = details['moved'], details['lost']
    if not isinstance(moved, dict):
        return False
    legacy_troops = 'troops_to_reserves' in details
    reserve_transfer = 'reserves' in moved and not legacy_troops
    caps = dict(_RELOCATION_STOCKS)
    if not reserve_transfer:
        del caps['reserves']
    if legacy_troops:
        caps['troops'] = facilities.LIMIT
    if any(not isinstance(stock, dict) or stock.keys() != caps.keys() for stock in (moved, lost)):
        return False
    for field, cap in caps.items():
        unit = capital_openings.UNIT if reserve_transfer or legacy_troops or field == 'population' else 1
        if any(type(value) is not int or value < 0 or value % unit for value in (moved[field], lost[field])):
            return False
        if moved[field] + lost[field] > cap:
            return False
    if (reserve_transfer or legacy_troops) and 'loot' not in details:
        return False
    if legacy_troops:
        reserves = details['troops_to_reserves']
        if type(reserves) is not int or not 0 <= reserves <= moved['troops']:
            return False
    if 'loot' in details:  # Saved receipts may omit the grain bonus or the entire loot entry.
        loot = details['loot']
        loot_limits = grain_units.stocks(_RELOCATION_LOOT)
        if (not isinstance(loot, dict) or loot.keys() - {'grain'} != {'gold', 'treasure'}
                or any(type(value) is not int or not 0 <= value <= loot_limits[field]
                       for field, value in loot.items())):
            return False
        return all(moved[field] + loot.get(field, 0) <= facilities.LIMIT for field in ('gold', 'grain'))
    return True


def validate_event(catalog, state, row):
    kind = row['kind']
    turn = state.extension.get(RECEIPTS, {}).get(kind)
    factions = EVENT_FACTIONS[kind]
    if kind == history_arc.kind('pallava'):
        factions = (catalog.data['initial_owners'].get('vijayapuri'),)
    cities = row['city_ids']
    if kind == history_arc.kind('longzhong'):
        cities_ok = type(turn) is int and cities == [history_arc.longzhong_city(state, turn)]
    elif kind in history_arc.STORIES and history_arc.STORIES[kind].key in history_arc.SOUTH:
        story = history_arc.opening_story(history_arc.STORIES[kind],catalog)
        cities_ok = cities == [city for city,_ in story.seats]
    elif kind == ALLIANCE_ENDED:
        cities_ok = (len(cities) == 2 and cities[0] != cities[1]
                     and all(city in side for city, side in zip(cities, JINGZHOU_FRONT)))
    elif kind == MARRIAGE:
        cities_ok = len(cities) == 2 and cities[0] != cities[1]
    else:
        cities_ok = cities == list(EVENT_CITIES[kind])
    details = row['details']
    people = list(_event_people(kind))
    if kind in history_arc.STORIES:
        details_ok = history_arc.valid_details(history_arc.STORIES[kind],details)
    elif kind in runan_campaign.PEOPLE:
        details_ok = runan_campaign.valid_details(kind, details)
    elif kind == LONGYOU_RESPONSE and details:
        joined = details.get('joined')
        details_ok = (set(details) == {'joined', 'governor_withdrew'}
                      and type(details['governor_withdrew']) is bool and isinstance(joined, list)
                      and joined == [pid for pid in LONGYOU_JOINERS if pid in joined])
        if details_ok:
            people = _longyou_people(kind, details)
    else:
        details_ok = _valid_relocation_details(details) if kind == DONG_ZHUO_RELOCATION else details == {}
    if (type(turn) is not int or row['turn'] != turn or row['audience'] != 'world' or not details_ok
            or (row['year'], row['month']) != _turn_date(catalog, turn)
            or row['day'] != 1 + 10 * ((turn - 1) % 3)
            or row['factions'] != list(factions) or not cities_ok
            or row['person_ids'] != people):
        raise ValueError('Historical campaign event')
