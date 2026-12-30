"""Fictional household origins affect artwork only. Fixed atlas order, 1-based."""
from itertools import combinations

from . import economic_regions, local_staff
from .local_portrait_data import WEIGHTS, PREVIOUS_WEIGHTS

KEYS = tuple(f'kin-{i:02d}' for i in range(1, 361))
EDITION = 4
REGIONS = (
    'plain', 'jiangdong', 'shu', 'south', 'steppe', 'northeast', 'wa', 'islands',
    'tarim', 'sogd', 'persia', 'central', 'gandhara', 'india', 'funan', 'pyu',
)
_GROUPS = {
    'plain': 'hebei zhongyuan guanzhong northwest xiyu',
    'jiangdong': 'jiangdong jianghuai jingxiang',
    'shu': 'bashu hanzhong huangzhong liangshao zhangzhung',
    'south': 'jingnan lingnan overseas',
    'steppe': 'xiongnu selenga zhangbei wuhuan danhan',
    'northeast': 'liaodong buyeo yilou goguryeo okjeo dongye baekje mokji saro gaya',
    'wa': 'matsura ito na fumi yamatai kuna toma',
    'islands': 'zhouhu tsushima iki',
    'tarim': 'cheshi shule qiuci yanqi yutian wucha shanshan',
    'sogd': 'sogd dayuan khwarazm',
    'persia': 'arsacid sasan balkh',
    'central': 'yueban wusun kangju',
    'gandhara': 'taxila ujjain',
    'india': 'madurai anuradhapura tamralipti paithan vijayapuri',
    'funan': 'funan linyi jinlin dunxun panpan langyaxiu yediao sidiao',
    'pyu': 'pyu shan',
}
_LOOKUP = {key: area for area, group in _GROUPS.items() for key in group.split()}
# Each row of the family plates contains two pairs of adult portraits.
_STYLES = ('han', 'han', 'han', 'han', 'steppe', 'east', 'east', 'east',
           'west', 'west', 'west', 'west', 'india', 'india', 'south', 'south')
_PAIRS = (('han','steppe'), ('han','west'), ('han','india'), ('han','south'),
          ('east','east'), ('steppe','west'), ('west','india'), ('india','south'),
          ('han','east'), ('steppe','east'), ('east','west'), ('east','india'),
          ('east','south'), ('steppe','india'), ('steppe','south'), ('west','south'))
_PAIR_INDEX = {tuple(sorted(pair)):i for i,pair in enumerate(_PAIRS)}


def region(city, locale):
    return _LOOKUP.get(locale or economic_regions.region(city), 'plain')


def local(area, gender):
    return KEYS[2 * REGIONS.index(area) + int(gender == 'female')]


def merge(a, b):
    """Integer weights in 1/1024ths. Largest remainders keep a stable total."""
    sums = {k: a.get(k, 0) + b.get(k, 0) for k in a.keys() | b.keys()}
    result = {k: v // 2 for k, v in sums.items()}
    odd = sorted(k for k, v in sums.items() if v % 2)
    for k in odd[:1024 - sum(result.values())]:
        result[k] += 1
    return {k: result[k] for k in sorted(result) if result[k]}


# The first 96 faces are the original release. New plates contain 12 pairs
# each, male followed by female. Keep this order independent of locale names.
_PALETTE = ('han', 'steppe', 'east', 'west', 'india', 'south')
_STYLE = dict(zip(REGIONS, _STYLES))
_DUOS = {frozenset(pair): i for i, pair in enumerate(combinations(_PALETTE, 2))}
_MULTI = {frozenset(group): offset + i for size, offset in ((3, 60), (4, 80))
          for i, group in enumerate(combinations(_PALETTE, size))}
# Steppe has one origin. The other five have multiple regional sets.
_REGIONAL = {style: 111 + 4*i for i, style in
             enumerate(('han', 'east', 'west', 'india', 'south'))}


def _new_face(pair, gender):
    return KEYS[96 + 2*pair + int(gender == 'female')]


def _multi_faces(size, ranked, gender):
    # Count distinct origins even if several use one costume tradition.
    main = ranked[0]
    regional = _REGIONAL[main] + size-2 if main in _REGIONAL else (131 if size == 3 else 95)
    group = frozenset(ranked[:size])
    slots = [_MULTI[group]] if len(group) == size else []
    slots.append(regional)
    # A parent or sibling can already occupy the primary portrait. Prefer
    # another dedicated face of the same arity before a local portrait.
    slots.extend(slot for styles, slot in _MULTI.items()
                 if len(styles) == size and group.issubset(styles) and slot not in slots)
    for style in ranked[1:]:
        if style in _REGIONAL:
            slots.append(_REGIONAL[style] + size-2)
    return [_new_face(slot, gender) for slot in slots]


def _dual_faces(ordered, weights, gender, roll):
    a, b = (_STYLE[key] for key in ordered)
    share = weights[ordered[0]]
    if a == b:
        if a == 'east':
            old = 32 + 4*_PAIR_INDEX[a, b] + int(gender == 'female')
            other = [KEYS[old + 2*int(share >= 768)]]
        else:
            other = []
        return [_new_face(_REGIONAL[a] + int(share >= 768), gender), *other]
    index = _DUOS[frozenset((a, b))]
    old = 32 + 4*_PAIR_INDEX[tuple(sorted((a, b)))] + int(gender == 'female')
    # Refine the balanced and dominant pools without rounding the pedigree.
    # The order is determined by shares, never by which parent came first.
    if share < 640:
        faces = [KEYS[old], _new_face(4*index, gender)]
        if roll % 2:
            faces.reverse()
        return faces
    reverse = _PALETTE.index(a) > _PALETTE.index(b)
    dominant = _new_face(4*index + 1 + int(reverse), gender)
    close = _new_face(96 + index if reverse else 4*index + 3, gender)
    if share >= 832:
        return [close, dominant, KEYS[old+2]]
    return [dominant, KEYS[old+2], close]


# Source order is fixed for saved children and computed once, not per child.
_BY_REGION = {area: tuple(k for k in local_staff.NAMES if _LOOKUP[k] == area)
              for area in REGIONS}


def _family_face(ordered, gender, roll, blocked, culture, expanded):
    pools = WEIGHTS if expanded else PREVIOUS_WEIGHTS
    # Prefer a local home in the same region. Families without a matching
    # home use one of the regional cultures, never the city of a later transfer.
    for area in ordered:
        locales = _BY_REGION[area]
        if locales and (area not in REGIONS[:4] or culture in locales):
            group = culture if culture in locales else locales[roll % len(locales)]
            if all(f'local-{group}-{key}' in blocked for key, _ in pools[group][gender == 'female']):
                return None
            return local_staff.choose(group, gender, roll // len(locales), blocked, expanded=expanded)[1]
        if expanded and area in REGIONS[:4]:
            return local_staff.home_face(gender, roll, blocked)
        choices = [local(area, gender)]
        if area in REGIONS[:4]:
            choices += [f'clerk-{i:02d}' for i in (range(8, 11) if gender == 'female' else range(1,8))]
        free = [key for key in choices if key not in blocked]
        if free:
            return free[roll % len(free)]
    # A fourth daughter may exhaust the three general women and her area's
    # extra face when her mother is also a generated officer.
    return next((local(area, gender) for area in REGIONS[:4] if local(area, gender) not in blocked), None)


def descendant(weights, gender, roll, parent_faces, sibling=0, *, edition=EDITION, culture=None):
    if edition == 1 or (edition == 2 and len(weights) == 1):
        return _original(weights, gender, roll, parent_faces, sibling)
    ordered = sorted(weights, key=lambda k: (-weights[k], k))
    if len(ordered) == 1:
        choices = []
    elif len(ordered) == 2:
        choices = _dual_faces(ordered, weights, gender, roll)
    else:
        totals = {}
        for key in ordered:
            style = _STYLE[key]
            totals[style] = totals.get(style, 0) + weights[key]
        ranked = sorted(totals, key=lambda k: (-totals[k], k))
        choices = _multi_faces(min(4, len(ordered)), ranked, gender)
    if edition >= 3:
        # A single seed for the parents, a stable rank for each same-sex child.
        # Reuse only after exhausting the pool, retaining all earlier assignments.
        blocked, cycle = set(parent_faces), []
        for i in range(sibling + 1):
            face = next((k for k in choices if k not in blocked), None)
            if face is None:
                face = _family_face(ordered, gender, roll + 7919*i, blocked, culture, edition >= 4)
            if face is None:
                return cycle[sibling % len(cycle)]
            blocked.add(face)
            cycle.append(face)
        return face
    available = [face for face in choices if face not in parent_faces]
    if len(weights) == 2 and sibling >= len(available):
        # All dedicated faces have been used by earlier siblings. Stay in
        # the two regional pools without repeating a parent's portrait.
        return _original(weights, gender, roll + sibling, parent_faces | set(choices), sibling)
    if available:
        return available[sibling % len(available)]
    return _original(weights, gender, roll, parent_faces, sibling)


def _original(weights, gender, roll, parent_faces, sibling):
    ordered = sorted(weights, key=lambda k: (-weights[k], k))
    major = ordered[0]
    choices = [local(k, gender) for k in ordered]
    if len(ordered) > 1:
        totals = {}
        for k in ordered:
            style = _STYLES[REGIONS.index(k)]
            totals[style] = totals.get(style,0) + weights[k]
        ranked = sorted(totals, key=lambda k:(-totals[k],k))
        pair = tuple(sorted(ranked[:2])) if len(ranked)>1 else (ranked[0],)*2
        if pair in _PAIR_INDEX:
            offset = 2 if (totals[ranked[0]] if len(ranked)>1 else weights[major]) >= 768 else 0
            slot = 32 + _PAIR_INDEX[pair]*4 + offset + int(gender == 'female')
            choices.insert(0,KEYS[slot])
            # Prefer the dedicated slot for the first child of each sex.
            # Later siblings can draw on either parent's local portrait pool.
            if not sibling and choices[0] not in parent_faces:
                return choices[0]
            choices = choices[1:]
    if len(ordered) == 1 or sibling:
        if major == 'plain':
            choices += [f'clerk-{i:02d}' for i in (range(8,11) if gender == 'female' else range(1,8))]
        locales = [key for key in local_staff.LEGACY_NAMES if _LOOKUP.get(key) == major]
        choices += [f'local-{key}-{i}' for key in locales
                    for i in ((4,5) if gender == 'female' else (1,2,3))]
    available = [x for x in choices if x not in parent_faces] or choices
    return available[roll % len(available)]
