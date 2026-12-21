"""Starting diplomacy for the reviewed scenario lineups."""

from itertools import combinations

FRIENDLY = 80
DISCORD = 40
DANGEROUS = 20
ENEMY = 0

HAN = ('han', 'ding_yuan', 'liu_yan', 'wu', 'gongsun_zan', 'dong_zhuo', 'ma_teng', 'shi_xie')
ANTI_DONG = (
    'yuan_shao', 'wei', 'shu', 'sun_jian', 'gongsun_zan', 'ma_teng', 'liu_biao',
    'yuan_shu', 'han_fu', 'kong_zhou', 'liu_dai', 'wang_kuang', 'qiao_mao',
    'yuan_yi', 'bao_xin', 'zhang_miao', 'zhang_chao', 'tao_qian', 'zhang_yang',
)
COALITIONS = {
    'mainland184-02': (HAN, 'yellow_turban'),
    'mainland190-01': (ANTI_DONG, 'dong_zhuo'),
}
RELATIONS = {
    'mainland194-06': (
        ('wei', 'shu', FRIENDLY), ('wei', 'tao_qian', FRIENDLY),
        ('yuan_shao', 'wei', FRIENDLY), ('shu', 'tao_qian', FRIENDLY),
        ('ma_teng', 'han_sui', FRIENDLY),
        ('wei', 'lubu', ENEMY), ('yuan_shao', 'gongsun_zan', ENEMY),
    ),
    'mainland198-03': (
        ('wei', 'shu', FRIENDLY), ('wei', 'lubu', ENEMY),
        ('shu', 'lubu', ENEMY), ('lubu', 'yuan_shu', FRIENDLY),
    ),
    'mainland200-01': (
        ('shu', 'yuan_shao', FRIENDLY), ('wei', 'yuan_shao', ENEMY),
        ('wei', 'shu', ENEMY), ('wu', 'liu_biao', DANGEROUS),
    ),
    'mainland202-06': (
        ('yuan_tan', 'yuan_shang', DISCORD), ('yuan_tan', 'wei', ENEMY),
        ('yuan_shang', 'wei', ENEMY), ('yuan_xi', 'wei', ENEMY),
    ),
    'mainland207-09': (
        ('wei', 'shu', ENEMY), ('wei', 'ma_teng', ENEMY), ('wu', 'liu_biao', ENEMY),
    ),
    'mainland208-10': (
        ('shu', 'wu', FRIENDLY), ('wei', 'wu', ENEMY),
        ('wei', 'shu', ENEMY), ('liu_zhang', 'zhang_lu', DISCORD),
    ),
    'mainland211-07-tongguan': (
        ('ma_teng', 'han_sui', FRIENDLY), ('ma_teng', 'wei', ENEMY),
        ('han_sui', 'wei', ENEMY), ('shu', 'liu_zhang', FRIENDLY),
    ),
    'mainland215-08': (('shu', 'wu', DISCORD), ('wu', 'wei', ENEMY)),
    'mainland217-07': (
        ('wei', 'wu', FRIENDLY), ('wei', 'shu', ENEMY), ('shu', 'wu', DISCORD),
    ),
    'mainland219-07': (
        ('wei', 'wu', FRIENDLY), ('wei', 'shu', ENEMY), ('shu', 'wu', ENEMY),
    ),
    'mainland221-07': (
        ('wei', 'wu', FRIENDLY), ('wei', 'shu', ENEMY), ('shu', 'wu', ENEMY),
    ),
}

TREATIES = {
    'mainland198-03': (('wei', 'shu'),),
    'mainland207-09': (('shu', 'liu_biao'),),
    'mainland211-07-tongguan': (('shu', 'liu_zhang'),),
    'mainland217-07': (('wei', 'wu'),),
    'mainland219-07': (('wei', 'wu'),),
}

LATE_COALITION = frozenset(('mainland227-02', 'mainland234-02', 'mainland238-01',
                            'mainland249-01', 'mainland263-05'))
LATE_RELATIONS = (('shu', 'wu', FRIENDLY), ('wei', 'shu', ENEMY), ('wei', 'wu', ENEMY))


def apply(catalog, state, pool, pair_key):
    scenario = catalog.data['id']
    present = {city.owner for city in state.cities.values()} - {'neutral'}
    defined = set(catalog.factions) - {'neutral'}
    relations = list(RELATIONS.get(scenario, ()))
    # Regional ties are gameplay estimates, not claims of formal alliances.
    # Sanguozhi 30 (Wa, Yilou, Okjeo) and Liang shu 54 (Dunsun).
    for a, b, score in (
        ('realm_yamatai', 'realm_kuna', DANGEROUS),
        ('realm_ito', 'realm_yamatai', FRIENDLY),
        ('realm_dunxun', 'realm_funan', 65),
        ('realm_okjeo', 'goguryeo', 45),
        ('realm_buyeo', 'realm_yilou', DANGEROUS if state.year >= 224 else DISCORD),
    ):
        if {a, b} <= present:
            pool['relations'].setdefault(pair_key(a, b), score)
    treaties = list(TREATIES.get(scenario, ()))
    if scenario in COALITIONS:
        members, opponent = COALITIONS[scenario]
        active = sorted(set(members) & present)
        treaties.extend(combinations(active, 2))
        relations.extend((owner, opponent, ENEMY) for owner in active)
    if scenario in LATE_COALITION:
        relations.extend(LATE_RELATIONS)
        treaties.append(('shu', 'wu'))
    for first, second in treaties:
        if {first, second} <= present:
            key = pair_key(first, second)
            pool['treaties'][key] = state.turn + 36
            pool['relations'].setdefault(key, 50)
    for first, second, score in relations:
        if {first, second} <= defined:
            pool['relations'][pair_key(first, second)] = score
