"""Current allowance for secondary marriages. The principal wife is separate."""
from . import battle_command, dated_events, history_arc

IMPERIAL = 120
ROYAL = 8

# A ceremonial portrait (notably Cao Cao's) is not proof of accession.
# Match the live standard, the reigning person and the dated event, not just a year.
_CROWNS = {
    ('han', '漢'): (None, ('historical-han-ling', 'historical-han-shao', 'historical-han-xian')),
    ('yuan_shu', '仲'): (None, (32,)),
    ('wei', '魏'): ('wei', (526, 501, 529, 530, 503)),
    ('shu', '漢'): ('han', (952, 945)),
    ('wu', '吳'): ('wu', (553, 578, 548, 554)),
    ('wei', '晉'): ('jin', (345,)),
}
_SOVEREIGNS = {history_arc.pid(p): court for court, (_, people) in _CROWNS.items() for p in people}


def register_ceiling(game, state, key):
    """A past ruler can retain his household after a succession or deposition."""
    person = state.officers.get(key)
    court = _SOVEREIGNS.get(person.person_id) if person else None
    if not court:
        return ROYAL
    owner, mark = court
    standard = game.catalog.factions.get(owner, {}).get('standard')
    if mark == '晉':  # The same Wei slot can change its standard during play.
        standard = ('晉', 265, 12)
    if standard and standard[0] == mark and (state.year, state.month) >= tuple(standard[1:]):
        return IMPERIAL
    return ROYAL


# Personal grants with an identifiable holder, not hereditary grants to the entire
# household. Dates without an exact month are scenario cutoffs, not historical dates.
# (person, first month at six, first month at eight). See docs/verification/kin55.
_GRANTS = {
    'wei': (
        (124, 19501, 0), (16, 19801, 0), (663, 19901, 0), (618, 20101, 0),
        (442, 20101, 0), (518, 20601, 0), (114, 21301, 0),
        (500, 21201, 22204), (516, 21201, 22204), (515, 21701, 22204),
        (528, 21701, 22204), (533, 0, 22204),
        (501, 22001, 22204), (344, 22002, 0), (346, 24902, 0), (348, 23901, 26403),
    ),
    'shu': (
        (147, 20004, 0), (656, 21001, 0), (271, 21907, 0), (769, 22104, 0),
        (440, 22306, 0), (189, 22306, 0), (596, 22306, 0), (203, 23410, 0),
        (924, 0, 22106), (964, 0, 22106), (941, 0, 25906),
    ),
    'wu': (
        (902, 22001, 0), (631, 22201, 0), (314, 22601, 0),
        (577, 22901, 0), (571, 0, 24208), (542, 0, 25201),
        (548, 0, 25201), (554, 25901, 0), (573, 25901, 0),
    ),
}


def allowances(game, state):
    """One short-lived index per menu, command or AI query. Never cache across actions."""
    limits = {}

    def grant(key, count):
        if key is not None and count > limits.get(key, 0):
            limits[key] = count

    for post in state.extension.get('domestic', {}).get('factions', {}).values():
        for key in post.get('specialists', {}).values():
            grant(key, 2)
        grant(post['civil'], 4)
        grant(post['military'], 4)
    for city in state.cities:
        grant(battle_command.governor(state, city), 3)
    leaders = state.extension['leaders']
    for key in leaders.values():
        grant(key, ROYAL)

    now = state.year * 100 + state.month
    pending = {choice['kind'] for choice in history_arc.view(game, state)}
    crowns = {}
    for row in dated_events.visible_factions(game.catalog, state):
        if not row.get('standard'):
            continue
        mark, year, month = row['standard']
        owner = row['id']
        rule = _CROWNS.get((owner, mark))
        if rule is None or now < year * 100 + month:
            continue
        chapter, people = rule
        if chapter and history_arc.kind(chapter) in pending:
            continue
        key = leaders.get(owner)
        person = state.officers.get(key)
        if person and person.alive and person.person_id in (history_arc.pid(p) for p in people):
            grant(key, IMPERIAL)
            crowns[owner] = mark

    for owner, rows in _GRANTS.items():
        for number, noble, prince in rows:
            key = game.catalog.ids.get(history_arc.pid(number))
            officer = state.officers.get(key)
            if not officer or officer.faction_id != owner:
                continue
            if prince and now >= prince and owner in crowns and crowns[owner] != '晉':
                grant(key, ROYAL)
            elif noble and now >= noble:
                grant(key, 6)
    return limits


def capacity(state, key, limits):
    # Generated clerks need an appointment. Enlisted children are regular officers.
    if key in limits:
        return limits[key]
    return int(type(key) is int or key in state.extension['households']['children'])
