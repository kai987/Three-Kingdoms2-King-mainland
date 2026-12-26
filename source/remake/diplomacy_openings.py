"""Starting diplomacy for the reviewed scenario lineups."""

from itertools import combinations

FRIENDLY = 80
DISCORD = 40
DANGEROUS = 20
ENEMY = 0

HAN = ('han', 'ding_yuan', 'liu_yan', 'shu', 'wu', 'gongsun_zan', 'dong_zhuo', 'ma_teng', 'shi_xie')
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


def frontier(date, modern=True, historical=True):
    """Sparse opening evidence. Only the period and polity IDs are static.

    See docs/verification/map-565/diplomacy.md for the sources, date cuts
    and estimated proxies. No city scan, permanent treaty or per-turn reset.
    """
    year = date // 100
    if not modern:
        yield from (
            ('realm_yamatai', 'realm_kuna', DANGEROUS),
            ('realm_ito', 'realm_yamatai', FRIENDLY),
            ('realm_dunxun', 'realm_funan', 65),
            ('realm_okjeo', 'goguryeo', 45),
            ('realm_buyeo', 'realm_yilou', DANGEROUS if year >= 224 else DISCORD),
        )
        return
    # Inferred caravan contacts. No treaties or automatic changes on later turns.
    # See docs/verification/map-566 for the distinction from recorded missions.
    yield 'realm_kangju','realm_sogd',70
    yield 'realm_kangju','realm_dayuan',60
    yield 'realm_sogd','realm_khwarazm',60
    yield 'realm_dayuan','realm_shule',55
    yield 'realm_sogd','realm_balkh' if year>=249 else 'realm_taxila',60
    if year < 224:
        yield 'realm_arsacid','realm_sogd',60
        yield 'realm_arsacid','realm_taxila',55
    else:
        yield 'realm_sasan','realm_taxila',30 if year<249 else 40
        yield 'realm_sasan','realm_balkh',85
        yield 'realm_sasan','realm_sogd',55
    if historical and 275 <= year < 280:
        # Jin shu 97: Kangju's horses during Taishi. Dayuan's investiture
        # in 285 is later than the last playable opening.
        yield 'realm_kangju','wei',70
    # Sanguozhi 30. Trade does not imply common command of the islands.
    yield 'realm_yamatai','realm_kuna',DANGEROUS
    yield 'realm_yamatai','realm_ito',FRIENDLY
    for island in ('na','fumi','matsura','tsushima','iki'):
        yield 'realm_yamatai','realm_'+island,65
    for near,far in (('tsushima','iki'),('tsushima','gaya'),('iki','matsura'),
                     ('gaya','saro'),('gaya','dongye'),('gaya','yamatai'),
                     ('zhouhu','mokji'),('zhouhu','baekje')):
        yield 'realm_'+near,'realm_'+far,60
    yield 'realm_okjeo','goguryeo',40
    yield 'realm_dongye','goguryeo',45
    # Liang shu 54 and western Deccan inscriptions.
    yield 'realm_dunxun','realm_funan',75
    if year < 225:
        yield 'realm_ujjain','realm_paithan',35
    if not historical:
        return
    yield 'realm_buyeo','realm_yilou',DANGEROUS if year >= 224 else DISCORD
    if 190 <= year < 239:
        yield 'realm_buyeo','gongsun',75
        yield 'goguryeo','gongsun',20 if year>=204 else 40
    if 220 <= year < 265:
        yield 'realm_buyeo','wei',75 if year>=245 else 65
    # 238-01 already supplies the 36-turn Liaodong pact, with its own score.
    if 23801 < date < 24201:
        yield 'goguryeo','wei',65
    if 242 <= year < 255:
        yield 'goguryeo','wei',15 if year<=246 else 35
    if 23812 <= date < 26501:
        yield 'realm_yamatai','wei',80 if year<=249 else 65
    if 246 <= year < 265:
        yield 'realm_dongye','wei',65
    # Only use the named court. 'wei' represents Jin in 279.
    if 22202 <= date < 26501:
        for state in ('shanshan','qiuci','yutian'):
            yield 'realm_'+state,'wei',70 if year<240 else 60
    if 229 <= year < 249:
        yield 'realm_taxila','wei',70
    if 227 <= year < 280:
        yield 'realm_funan','wu',72
        yield 'realm_linyi','wu',60
    if 247 <= year < 264:
        yield 'realm_liangshao','shu',60
        yield 'realm_liangshao','wei',40
    if 220 <= year < 235:
        yield 'realm_danhan','realm_zhangbei',30 if year<233 else 60
        yield 'realm_zhangbei','wei',70 if year<233 else 35
        yield 'realm_danhan','wei',70 if year<224 else 35
    # Han service, Neihuang, Pingyang, then the post-206 accommodation.
    if date < 18803:
        yield 'south_xiongnu','han',85
        yield 'south_xiongnu','yellow_turban',20
    elif year < 195:
        if 190 <= year <= 191:
            yield 'south_xiongnu','yuan_shao',60
        if year >= 192:
            yield 'south_xiongnu','wei',20
            yield 'south_xiongnu','yuan_shao',35
    elif year == 202:
        yield 'south_xiongnu','gao_gan',70
        yield 'south_xiongnu','wei',30
    elif 206 <= year < 217:
        yield 'south_xiongnu','wei',65


def apply(catalog, state, pool, pair_key):
    scenario = catalog.data['id']
    present = {city.owner for city in state.cities.values()} - {'neutral'}
    defined = set(catalog.factions) - {'neutral'}
    relations = list(RELATIONS.get(scenario, ()))
    if catalog.data.get('full_world'):
        modern = catalog.data.get('frontier_diplomacy') == 1
        historical = catalog.data.get('main_scenario',{}).get('group') != 'if'
        for a, b, score in frontier(state.year*100+state.month, modern, historical):
            if a in present and b in present:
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
