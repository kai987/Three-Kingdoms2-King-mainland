"""One-time family and political context for the dated household register.

Dates are scenario cutoffs, not asserted event months. The values are game
parameters. Never advance these relationships from the campaign calendar.
"""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations

from . import historical_women, marriage_lineage, marriage_register, officer_relations, succession

DEFAULTS = dict(parent=95, foster=92, grandparent=90, sibling=88, relative=82, sworn=90)
# Ordered milestones. Later rows for the same two people supersede earlier ones.
MILESTONES = (
    # S7: service under Ding Yuan, oath with Dong Zhuo, halberd incident (undated).
    (18806, 987, 694, 82, 'kin'),
    (18909, 987, 694, 0, 'betray'),
    (18909, 987, 736, 86, 'oath'),
    (19110, 987, 736, 25, 'rift'),
    (19204, 987, 736, 0, 'betray'),
    # S6: two Yuan camps, then the disputed succession in Hebei.
    (19101, 35, 32, 25, 'rift'),
    (19301, 35, 32, 10, 'rift'),
    (20206, 37, 34, 18, 'succession'),
    (20206, 37, 29, 45, 'succession'),
    (20306, 37, 34, 5, 'succession'),
    (20409, 37, 29, 30, 'succession'),
    # S35: Jingzhou. The stepmother's hostility is distinct from rivalry.
    (20701, 953, 929, 48, 'succession'),
    (20701, 321, 929, 15, 'succession'),
    (20701, 929, 946, 35, 'succession'),
    # S19, S5, S9: Wei succession and marital estrangement.
    (21401, 526, 516, 38, 'succession'),
    (21710, 526, 516, 22, 'succession'),
    (22001, 526, 516, 12, 'succession'),
    (22010, 526, 459, 25, 'rift'),
    (22106, 526, 459, 0, 'rift'),
    (22901, 126, 'qinghe', 20, 'rift'),
    # S40: Keep Liu Feng's earlier adoption distinct from his later fall.
    (21912, 952, 959, 40, 'rift'),
    (22010, 952, 959, 5, 'rift'),
    # S8: Gongsun Yuan dispossesses his uncle.
    (22812, 262, 263, 8, 'betray'),
    # S47, S50, S59: Wu's two palaces. Do not assume all siblings were rivals.
    (24201, 582, 'langya', 12, 'rift'),
    (24201, 582, 542, 25, 'succession'),
    (24401, 542, 571, 10, 'succession'),
    (24401, 582, 580, 20, 'succession'),
    (24401, 553, 542, 45, 'succession'),
    (25009, 553, 542, 15, 'succession'),
    (25009, 553, 571, 5, 'succession'),
    (25508, 582, 580, 0, 'betray'),
)
# Xu's dismissal and Ding's separation follow the same cutoffs as the register.
SEPARATIONS = {(521, 'ding'): 5, (553, 'xu'): 25}


def milestones(date):
    for start, a, b, score, why in MILESTONES:
        if date >= start:
            yield marriage_register._pid(a), marriage_register._pid(b), score, why
    for (a, b), score in SEPARATIONS.items():
        x, y = marriage_register._pid(a), marriage_register._pid(b)
        if date >= marriage_register.BY_PAIR[x, y].end:
            yield x, y, score, 'former'


@lru_cache(maxsize=2)
def family_links(expanded):
    """Only immutable person IDs. The runtime roster is rejoined on every pass."""
    from . import households as h
    parents, siblings, grandparents = h._kin(expanded, True)
    foster = set(marriage_lineage.FOSTER + marriage_lineage.ADOPTIONS)
    policy = officer_relations.policy()
    foster.update((r['ruler_id'], r['person_id']) for r in (*policy['records'], *policy['exceptions'])
                  if r['kind'] == 'adopted')
    # The two literary father-son ties of Lü Bu have their own time line.
    lu = marriage_register._pid(987)
    links = {}

    def add(a, b, kind):
        key = tuple(sorted((a, b)))
        if a != b and (key not in links or DEFAULTS[kind] > DEFAULTS[links[key][2]]):
            links[key] = (a, b, kind)

    children = defaultdict(set)
    for child, ids in parents.items():
        for parent in ids:
            if (parent, child) in foster:
                continue
            children[parent].add(child)
            add(parent, child, 'parent')
    for parent, child in foster:
        if child != lu:
            add(parent, child, 'foster')
    for child, ids in grandparents.items():
        for ancestor in ids:
            add(ancestor, child, 'grandparent')
    for parent, kids in children.items():
        for child in kids:
            for grandchild in children.get(child, ()):
                add(parent, grandchild, 'grandparent')
        for a, b in combinations(sorted(kids), 2):
            add(a, b, 'sibling')
    for a, ids in siblings.items():
        for b in ids:
            add(a, b, 'sibling')
    for kind, a, b in (*succession._family_rows(), *marriage_lineage.BLOOD,
                       *(historical_women.family() if expanded else ())):
        if kind in ('uncle_nephew', 'cousin'):
            add(a, b, 'relative')
    # Include aunts/uncles and first cousins even if their shared ancestor is
    # reference-only. Do not propagate affinity through an entire clan.
    for a, b, kind in tuple(links.values()):
        if kind != 'sibling':
            continue
        for child in children.get(a, ()):
            add(b, child, 'relative')
            for cousin in children.get(b, ()):
                add(child, cousin, 'relative')
        for child in children.get(b, ()):
            add(a, child, 'relative')
    return tuple(sorted(links.values()))


def seed(game, state, slots):
    from . import officer_bonds as bonds
    data = bonds.graph(state)
    date = state.year * 100 + state.month
    scenario = game.catalog.data.get('main_scenario', {})
    historical = not (scenario.get('fictional') or scenario.get('group') == 'if')
    for union in marriage_register.DATED:
        a, b = slots.get(union.husband), slots.get(union.wife)
        if a is not None and b is not None and date < union.end:
            edge = bonds._edge(data, a, b)
            if edge['kind'] == 'peer' or union.active(date):
                edge.update(value=80, why='match')
    if historical:
        for first, second, value, why in milestones(date):
            if first in slots and second in slots:
                edge = bonds._edge(data, slots[first], slots[second])
                if why == 'former':
                    edge.update(kind='former', a=slots[first], b=slots[second])
                edge.update(value=value, why=why)
