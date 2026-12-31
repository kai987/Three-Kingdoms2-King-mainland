"""Current allowance for secondary marriages. The principal wife is separate."""
from collections import Counter, defaultdict
from functools import lru_cache

from . import battle_command, dated_events, history_arc, officer_bonds
from .officers import experience_tier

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
# (person, first month at six, first month at eight). See docs/verification/kin55 and kin57.
_GRANTS = {
    'wei': (
        (124, 19501, 0), (16, 19801, 0), (663, 19901, 0), (618, 20101, 0),
        (442, 20101, 0), (518, 20601, 0), (511, 20809, 0), (114, 21301, 0), (505, 22002, 0),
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


@lru_cache(maxsize=2)
def _fixed_family(expanded):
    """Only immutable catalogue links are shared between campaigns."""
    from . import households as h, officer_relations, succession
    base, siblings, grandparents = h._kin(expanded, True)
    # A falling-out (e.g. Liu Bei and Liu Feng) changes loyalty, not adoption.
    # Do not change the shared marriage eligibility cache.
    parents = {child: family.copy() for child, family in base.items()}
    for row in officer_relations.policy()['exceptions']:
        if row['kind'] == 'adopted':
            parents.setdefault(row['person_id'], set()).add(row['ruler_id'])
    children, peers = defaultdict(set), defaultdict(set)
    for child, family in parents.items():
        for parent in family:
            children[parent].add(child)
    for group in children.values():
        for person in group:
            peers[person].update(group - {person})
    for person, group in siblings.items():
        peers[person].update(group)
    # The loyalty policy is keyed by ruler, which can be the younger party.
    # Keep directed collateral links separate from parentage and inheritance.
    nephews, grandchildren = defaultdict(set), defaultdict(set)
    pid = history_arc.pid
    for elder, younger in ((771, 766), (638, 625), (736, 727), (521, 505)):
        nephews[pid(elder)].add(pid(younger))
    for kind, a, b in h.marriage_lineage.BLOOD:
        if kind == 'uncle_nephew':
            nephews[a].add(b)
    for child, elders in grandparents.items():
        for elder in elders:
            grandchildren[elder].add(child)
    # Cao Hong belongs to Cao Cao's generation and Cao Xiu to Cao Pi's.
    cross_generation = {(pid(526), pid(511)), (pid(505), pid(521))}
    for kind, a, b in (*succession._family_rows(), *h.marriage_lineage.BLOOD):
        if kind == 'cousin' and (a, b) not in cross_generation:
            peers[a].add(b)
            peers[b].add(a)
    return children, peers, parents, siblings, nephews, grandchildren


def _kinship(game, state, adopted, used, grant, inherited):
    from . import households as h
    pool = state.extension[h.FIELD]
    children, peers, parents, siblings, nephews, grandchildren = _fixed_family(
        h.historical_women.present(state))
    additions, extra_parents = defaultdict(set), defaultdict(set)

    def connect(parent, child):
        additions[parent].add(child)
        extra_parents[child].add(parent)

    for child, row in pool['children'].items():
        for parent in pool['couples'][row['pair']]['parents']:
            connect(h._identity(state, parent), child)
    for child, parent in adopted.items():
        connect(parent, child)

    def offspring(person):
        return children.get(person, set()) | additions.get(person, set())

    def slot(person):
        return game.catalog.ids.get(person, person)

    social = officer_bonds.graph(state)
    sworn = defaultdict(set)
    if social:
        for edge in social['edges'].values():
            if edge['kind'] == 'sworn':
                a, b = (h._identity(state, edge[k]) for k in ('a', 'b'))
                sworn[a].add(b)
                sworn[b].add(a)
    else:
        for p in officer_bonds.SWORN_TRIO:
            sworn[p].update(officer_bonds.SWORN_TRIO)

    # Only direct sworn ties count. Descend through daughters and sisters too,
    # without following spouses or recursively collecting a peer's sworn ties.
    for owner, key in state.extension['leaders'].items():
        leader = state.officers.get(key)
        if not leader or not leader.alive:
            continue
        root = leader.person_id
        level = {root} | peers.get(root, set()) | sworn.get(root, set())
        for parent in parents.get(root, set()) | extra_parents.get(root, set()):
            level.update(offspring(parent))
            level.update(nephews.get(parent, ()))
            for relative in siblings.get(parent, ()):
                level.update(offspring(relative))
        seen = set()
        for amount in (ROYAL, 6, 4, 2):
            if amount == 6:
                level.update(nephews.get(root, ()))
            elif amount == 4:
                level.update(grandchildren.get(root, ()))
            level.difference_update(seen)
            seen.update(level)
            for person in level:
                ident = slot(person)
                officer = state.officers.get(ident)
                if officer and officer.faction_id == owner:
                    grant(ident, amount)
            if amount > 2:
                level = {child for parent in level for child in offspring(parent)}

    # A grant belongs to the deceased parent. It also works for a posthumous
    # child and for sons who enter service or change allegiance years later.
    for parent, amount in pool.get('consort_legacy', {}).items():
        for child in offspring(parent):
            key = slot(child)
            if key in state.officers:
                if inherited is not None:
                    inherited[key] = max(inherited.get(key, 0), amount)
                grant(key, max(amount, min(ROYAL, used.get(key, 0))))


def allowances(game, state, *, adopted=None, used=None, inherited=None):
    """One short-lived index per menu, command or AI query. Never cache across actions."""
    limits = {}

    def grant(key, count):
        if key is not None and count > limits.get(key, 0):
            limits[key] = count

    for post in state.extension.get('domestic', {}).get('factions', {}).values():
        for key in post.get('specialists', {}).values():
            grant(key, 3)
        grant(post['civil'], ROYAL)
        grant(post['military'], ROYAL)
    for city in state.cities:
        grant(battle_command.governor(state, city), 4)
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
            if number == 511 and 22604 <= now < 22606:  # Cao Hong lost his fief until Cao Rui's accession.
                continue
            key = game.catalog.ids.get(history_arc.pid(number))
            officer = state.officers.get(key)
            if not officer or officer.faction_id != owner:
                continue
            if prince and now >= prince and owner in crowns and crowns[owner] != '晉':
                grant(key, ROYAL)
            elif noble and now >= noble:
                grant(key, 6)
    if adopted is None:
        adopted = officer_bonds.adoptive_parents(state)
    _kinship(game, state, adopted, used or {}, grant, inherited)
    return limits


def capacity(state, key, limits):
    role = limits.get(key, 0)
    if not role and type(key) is not int and key not in state.extension['households']['children']:
        return 0
    officer = state.officers.get(key)
    return max(role, 1 + experience_tier(officer.experience) if officer else 1)


def death_recorder(game, state):
    """Lazily capture the situation just before the first loss in this death batch."""
    from . import households as h
    pool = state.extension.get(h.FIELD)
    snapshot = None

    def remember(officer):
        nonlocal snapshot
        if not pool or not officer.alive or h.female(state, officer):
            return
        if snapshot is None:
            used = Counter(row['parents'][0] for row in pool['couples']
                           if row.get('secondary') and h._active(state, row))
            snapshot = allowances(game, state, used=used), used
        limits, used = snapshot
        key = officer.runtime_id
        amount = min(ROYAL, max(used[key], capacity(state, key, limits)))
        if amount:
            pool.setdefault('consort_legacy', {})[officer.person_id] = amount

    return remember
