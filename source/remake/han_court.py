"""Eastern Han openings and the two 189 accessions (Hou Hanshu 8–9)."""
from hashlib import sha256

from . import equipment, officer_relations
from .officers import initialize_officer

LING = 'historical-han-ling'
SHAO = 'historical-han-shao'
XIAN = 'historical-han-xian'
HE_JIN = 'san14-candidate-0132'
SOURCE = 'https://zh.wikisource.org/zh-hant/後漢書/卷'
# Ages follow the annals' inclusive reckoning. Five ratings are game design.
_COURT = (
    (LING, 1196, '刘宏', '漢靈帝', 156, 168, 189, (24, 18, 42, 27, 48)),
    (SHAO, 1197, '刘辩', '漢少帝', 173, 189, 190, (19, 14, 36, 30, 52)),
    (XIAN, 1198, '刘协', '漢獻帝', 181, 189, 234, (35, 21, 68, 61, 72)),
)
_TITLES = {
    LING: ('汉灵帝', '漢霊帝'),
    SHAO: ('汉少帝', '漢少帝'),
    XIAN: ('汉献帝', '漢献帝'),
}
_ACCESSIONS = {
    LING: (4, SHAO, '漢靈帝劉宏崩，皇子劉辯即位，是為少帝。'),
    SHAO: (9, XIAN, '少帝劉辯退位，陳留王劉協即位，是為獻帝。'),
}


def opening(data, digest):
    if data['id'] not in ('mainland184-02', 'mainland188-06') or data.get('han_court'):
        return digest
    if data['main_scenario'].get('group') == 'if':
        return digest
    data['han_court'] = 1
    start = [data['start_year'], data['start_month']]
    people = []
    for pid, ident, name, title, birth, service, death, abilities in _COURT:
        command, force, intellect, politics, charisma = abilities
        source = SOURCE + ('9' if pid == XIAN else '8')
        stats = dict(leadership=command, martial_strength=force, intellect=intellect,
                     politics=politics, charisma=charisma)
        people.append(dict(
            person_id=pid, runtime_id=ident, name=name, aliases=[title, title[1:]], politics_source='estimated',
            regnal_title={'zh-Hans': _TITLES[pid][0], 'zh-Hant': title, 'ja': _TITLES[pid][1]},
            birth_year=birth, service_year=service, death_year=death,
            chronology_basis='《後漢書》靈帝紀、獻帝紀。出仕年採即位年。',
            initialization=dict(schema='tk2-officer-initialization-v1', health=80,
                                default_loyalty=80, source_loyalty=None),
            profile=dict(health_max=80, martial_strength=force, intellect=intellect, virtue=charisma,
                         terrain_affinity=0, source_stats=stats),
            ability_source=dict(kind='historical_authorial_game_design', source_urls=[source],
                                notes='本作五維設定，非史料數值。')))
        status = 'serving' if pid == LING else 'future'
        date = start if pid == LING else [189, 4 if pid == SHAO else 9]
        data['era_assignments'][pid] = dict(
            status=status, source_status='historical_named_supplement', city='henan', faction='han',
            year_state='available' if pid == LING else 'not_appeared', death_year_resolved=False,
            planning_complete=True, placement_basis='han_court', posting_reference=None,
            placement_review=dict(basis='han_court', historical_certainty='imperial_annals',
                                  source_urls=[source], note=title+'即位'),
            appearance_plan=dict(start=date, end=[death, 12], city='henan', status=status, basis='han_court'))
        # Admission is tied to the throne. Neither prince is a recruitable free officer.
        data['appearance_windows'][pid] = []
    data['people'].extend(people)
    data['officer_count'] += len(people)
    data['equipment_initial'].update(equipment.build_initials(people, ()))
    faction = next(row for row in data['factions'] if row['id'] == 'han')
    faction.update(standard=['漢', *start], name=people[0]['name'], captain=people[0]['name'], initial_officers=faction['initial_officers']+1)
    data['faction_rulers']['han'] = people[0]['runtime_id']
    next(row for row in data['initial_officers'] if row['person_id'] == HE_JIN)['ruler'] = False
    data['initial_officers'].append(dict(person_id=LING, city='henan', ruler=True, troops=0,
                                         court_only=True, resolve_death_year=False))
    posting = data['era_assignments'][HE_JIN]
    placement = data['placement_completion']
    review = posting['placement_review']
    placement['bases'][review['basis']] -= 1
    placement['reference_classes'][review['historical_certainty']] -= 1
    posting.update(placement_basis='han_court', source_ruler='劉宏',
        posting_reference=None, placement_review=dict(basis='han_court', source_urls=[SOURCE+'69'],
            historical_certainty='imperial_annals', note='何進居洛陽，奉漢靈帝。'))
    coverage = data['coverage']
    for key in ('library', 'configured_profiles', 'health_configured', 'affinity_configured',
                'new_historical_people', 'placement_plans'):
        coverage[key] += len(people)
    for key in ('initial_serving', 'planned_serving'):
        coverage[key] += 1
    coverage['future_plans'] += 2
    placement['people'] += len(people)
    placement['future_plans'] += 2
    placement['bases']['han_court'] = placement['reference_classes']['imperial_annals'] = len(people) + 1
    scenario = data['main_scenario']
    summary = scenario['summary_i18n']
    office = '河南尹' if start[0] == 184 else '大將軍'
    summary['zh-Hant'] = f'漢靈帝劉宏在位，何進任{office}。' + summary['zh-Hant'].replace('何進直轄', '朝廷直轄')
    summary['ja'] = ('漢の霊帝劉宏が洛陽にあり、何進は' + office.replace('將','将') + 'を務めます。'
                     + summary['ja'].replace('何進の直轄', '朝廷の直轄'))
    for history in data['city_history'].values():
        record = history.get('opening', {})
        if 'note' in record:
            record['note'] = record['note'].replace('何进4城', '汉廷（攻略作何进）4城').replace('何進直轄', '朝廷直轄')
    data['city_history']['henan']['opening']['note'] = f'漢靈帝劉宏在洛陽，何進任{office}。'
    scenario['summary'] = summary['zh-Hant']
    return sha256(('han-court-1:' + digest).encode()).hexdigest()


def reserved_ruler(state, owner):
    """Keep the reigning emperor out of automatic escort and field orders."""
    if owner == 'han':
        ident = state.extension['leaders'].get(owner)
        ruler = state.officers.get(ident)
        if ruler and ruler.person_id in (LING, SHAO, XIAN):
            return ident
    return None


def process(game, state):
    """One monthly check, shared by player and observer. Never replace a different ruler."""
    x = state.extension
    if (state.year != 189 or state.month < 4 or not game.catalog.data.get('han_court')
            or x.get('lifespan') == 'none' or 'han' in x['pending_succession']):
        return
    ruler = state.officers.get(x['leaders'].get('han'))
    if not ruler or not ruler.alive or ruler.faction_id != 'han' or ruler.person_id not in _ACCESSIONS:
        return
    month, pid, note = _ACCESSIONS[ruler.person_id]
    # If the court was still away through August, do not stage two accessions
    # in one month. The later heir takes the throne at the first safe return.
    if ruler.person_id == LING and state.month >= 9:
        pid, note = XIAN, '漢靈帝劉宏崩，劉協繼承帝位。'
    ident = game.catalog.ids[pid]
    if state.month < month or ident in state.officers:
        return
    # Defer until return instead of removing a marching commander or their soldiers.
    if ruler.runtime_id in game._march_ids(state):
        return
    home = next((c for c in state.cities.values() if ruler.runtime_id in c.roster.officer_ids), None)
    if not home or home.owner != 'han':
        return
    seat = home
    if ruler.person_id == LING:
        from .dated_events import retire_resident
        retire_resident(game, state, ruler, home)
    else:
        # Liu Bian was deposed, not killed in September. He still occupies a slot.
        if game._city_occupancy(state, seat) >= game.catalog.rules.city_officer_capacity:
            seat = next((c for c in state.cities.values() if c.owner == 'han'
                         and game._city_occupancy(state, c) < game.catalog.rules.city_officer_capacity), None)
            if not seat:
                return
        ruler.loyalty = min(99, ruler.loyalty)
    state.officers[ident] = initialize_officer(game.catalog.definitions[pid], ident, game.catalog.profiles[ident],
        year=state.year, faction_id='han', is_ruler=True, rules=game.catalog.rules)
    seat.roster.officer_ids.append(ident)
    x['leaders']['han'] = ident
    officer_relations.apply_faction(game, state, 'han')
    game._note(state, note)
