"""Fictional household origins affect artwork only. Fixed atlas order, 1-based."""
from . import economic_regions, local_staff

KEYS = tuple(f'kin-{i:02d}' for i in range(1, 97))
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
    'gandhara': 'taxila',
    'india': 'madurai anuradhapura tamralipti',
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


def descendant(weights, gender, roll, parent_faces, sibling=0):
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
        locales = [key for key in local_staff.NAMES if _LOOKUP.get(key) == major]
        choices += [f'local-{key}-{i}' for key in locales
                    for i in ((4,5) if gender == 'female' else (1,2,3))]
    available = [x for x in choices if x not in parent_faces] or choices
    return available[roll % len(available)]
