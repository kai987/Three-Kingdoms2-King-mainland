"""Dated historical events tied to playable scenario fronts."""

from typing import NamedTuple

from . import canals, works_catalog


LONGYOU_RESPONSE = 'historical_longyou_response'
LONGYOU_CITIES = ('nanan', 'tianshui', 'anding')
LONGYOU_JOINERS = ('san14-candidate-0203', 'san14-candidate-0972', 'san14-candidate-0010', 'san14-candidate-0408')
LONGYOU_GOVERNOR = 'san14-candidate-0764'
DONG_ZHUO_RELOCATION = 'historical_dong_zhuo_relocation'
WUHUAN_EXPEDITION = 'historical_wuhuan_expedition'
GOGURYEO_EXPEDITION = 'historical_goguryeo_expedition'
ZHANG_LIAO = 'san14-candidate-0663'
CAO_CHUN = 'san14-candidate-0514'
ZHANG_HE = 'san14-candidate-0618'
CAO_CAO = 'san14-candidate-0521'
TIAN_CHOU = 'san14-candidate-0712'
GUANQIU_JIAN = 'san14-candidate-0152'
WANG_QI = 'san14-candidate-0046'
DONGCHEON = 'historical-goguryeo-dongcheon'

# The expedition staging points are the playable equivalents of the historical
# approaches. The first listed officer commands the on-map column.
FRONTIER_SORTIES = {
    WUHUAN_EXPEDITION: ('liaoxi', 'liucheng', 'wuhuan', (ZHANG_LIAO, CAO_CAO, CAO_CHUN, ZHANG_HE), (207, 8)),
    GOGURYEO_EXPEDITION: ('xuantu', 'guonei', 'goguryeo', (GUANQIU_JIAN, WANG_QI), (245, 12)),
}


class Chapter(NamedTuple):
    start: tuple[int, int]
    end: tuple[int, int]
    leaders: tuple[tuple[str, str], ...]
    holdings: tuple[tuple[str, str], ...]
    officers: tuple[tuple[str, str], ...]
    cities: tuple[str, ...]
    people: tuple[str, ...]
    note: str
    approaches: tuple[str, ...] = ()
    targets: tuple[str, ...] = ()


# Chronicles have no scripted conquest, expedition order or change of AI plans.
WU_FUNAN = 'historical_wu_funan'
XIPING_REVOLT = 'historical_xiping_revolt'
QU_YAN = 'san14-candidate-0190'
SU_ZE = 'san14-candidate-0536'
JIUZHEN_REVOLT = 'historical_jiuzhen_revolt'
SUN_QUAN = 'san14-candidate-0553'
LU_DAI = 'san14-candidate-0985'
LU_YIN = 'san14-candidate-0897'

CHAPTERS = {
    **{kind: Chapter(w.date, w.date, (), (), (), (w.city,), (), w.notice)
       for kind, w in works_catalog.EVENTS.items()},
    # Calendar chronicles belong to the waterways, not to a particular ruler.
    **{canals.kind(k): Chapter(w.start, w.start, (), (), (), (w.route.split(':')[0],), (),
                               w.name+'動工。'+w.note) for k,w in canals.WORKS.items()},
    WU_FUNAN: Chapter(
        # Scenario window after Shi Hui. Lü Dai's biography does not name the
        # emissary. Liang shu 54 separately names the two envoys to Funan.
        start=(227, 2), end=(230, 12),
        leaders=(('wu', SUN_QUAN),),
        holdings=(('nanhai', 'wu'), ('jiaozhi', 'wu')),
        officers=((LU_DAI, 'wu'),),
        cities=('nanhai', 'jiaozhi'), people=(SUN_QUAN, LU_DAI),
        note='呂岱平交州後，遣使南行宣化。',
    ),
    # The spring window is a game estimate after Cao Cao's death.
    # Wei succession can differ between saves, so check the frontier officers.
    XIPING_REVOLT: Chapter(
        start=(220, 2), end=(220, 5), leaders=(),
        holdings=(('xiping', 'wei'), ('jincheng', 'wei')),
        officers=((SU_ZE, 'wei'),),
        cities=('xiping', 'jincheng'), people=(QU_YAN, SU_ZE),
        note='西平麴演起事，自稱護羌校尉。金城太守蘇則出兵。',
    ),
    JIUZHEN_REVOLT: Chapter(
        start=(248, 1), end=(248, 12),
        leaders=(('wu', SUN_QUAN),),
        holdings=(('jiuzhen', 'wu'), ('jiaozhi', 'wu')),
        officers=((LU_YIN, 'wu'),),
        cities=('jiuzhen', 'jiaozhi'), people=(SUN_QUAN, LU_YIN),
        note='九真趙嫗起事，吳遣陸胤赴交州。',
    ),
    'historical_youzhou_pacification': Chapter(
        start=(188, 6), end=(188, 12),
        leaders=(('liu_yu', 'san14-candidate-0932'), ('zhang_chun', 'san14-candidate-0628')),
        holdings=(('yan', 'liu_yu'), ('yuyang', 'zhang_chun')),
        officers=(('san14-candidate-0266', 'liu_yu'), ('san14-candidate-0612', 'zhang_chun')),
        cities=('liaoxi', 'yuyang', 'yan'),
        people=('san14-candidate-0932', 'san14-candidate-0266', 'san14-candidate-0628', 'san14-candidate-0612'),
        note='劉虞出鎮幽州。',
    ),
    'historical_dong_zhuo_coalition': Chapter(
        start=(190, 1), end=(190, 12),
        leaders=(('wang_kuang', 'san14-candidate-0047'), ('dong_zhuo', 'san14-candidate-0736'), ('yuan_shao', 'san14-candidate-0035'), ('wei', 'san14-candidate-0521')),
        holdings=(('henei', 'wang_kuang'), ('henan', 'dong_zhuo'), ('bohai', 'yuan_shao')),
        officers=(),
        cities=('bohai', 'henei', 'henan'),
        people=('san14-candidate-0035', 'san14-candidate-0047', 'san14-candidate-0521', 'san14-candidate-0736'),
        approaches=('henei',),
        targets=('henan',),
        note='關東諸軍討董卓。',
    ),
    DONG_ZHUO_RELOCATION: Chapter(
        start=(190, 2), end=(190, 2),
        leaders=(('dong_zhuo', 'san14-candidate-0736'),),
        holdings=(('henan', 'dong_zhuo'), ('jingzhao', 'dong_zhuo')),
        officers=(),
        cities=('henan', 'jingzhao'),
        people=('san14-candidate-0736',),
        note='董卓迫漢獻帝遷都長安，洛陽宮室遭焚。',
    ),
    'historical_sun_jian_jingzhou': Chapter(
        start=(191, 10), end=(191, 12),
        leaders=(('sun_jian', 'san14-candidate-0551'), ('liu_biao', 'san14-candidate-0953'), ('yuan_shu', 'san14-candidate-0032')),
        holdings=(('changsha', 'sun_jian'), ('xiangyang', 'liu_biao'), ('nanyang', 'yuan_shu')),
        officers=(),
        cities=('changsha', 'nanyang', 'jiangxia', 'xiangyang'),
        people=('san14-candidate-0551', 'san14-candidate-0953', 'san14-candidate-0032'),
        approaches=('changsha', 'wuling'),
        targets=('jiangxia', 'nanjun'),
        note='孫堅進兵荊州。',
    ),
    'historical_yanzhou_counteroffensive': Chapter(
        start=(194, 6), end=(194, 10),
        leaders=(('wei', 'san14-candidate-0521'), ('lubu', 'san14-candidate-0987')),
        holdings=(('jiyin', 'wei'), ('dongjun', 'lubu')),
        officers=(('san14-candidate-0393', 'wei'), ('san14-candidate-0671', 'lubu')),
        cities=('jiyin', 'chenliu', 'dongjun'),
        people=('san14-candidate-0521', 'san14-candidate-0393', 'san14-candidate-0987', 'san14-candidate-0671'),
        approaches=('jiyin',),
        targets=('dongjun',),
        note='兗州之變・濮陽攻防。',
    ),
    'historical_welcome_han_emperor': Chapter(
        start=(196, 6), end=(196, 9),
        leaders=(('wei', 'san14-candidate-0521'),),
        holdings=(('chenliu', 'wei'), ('yingchuan', 'wei')),
        officers=(('san14-candidate-0393', 'wei'), ('san14-candidate-0689', 'wei'), ('san14-candidate-0511', 'wei')),
        cities=('chenliu', 'yingchuan', 'henan'),
        people=('san14-candidate-0521', 'san14-candidate-0393', 'san14-candidate-0689', 'san14-candidate-0511'),
        note='曹操商議奉迎天子。',
    ),
    'historical_xiapi_expedition': Chapter(
        start=(198, 9), end=(198, 12),
        leaders=(('wei', 'san14-candidate-0521'), ('lubu', 'san14-candidate-0987'), ('shu', 'san14-candidate-0952')),
        holdings=(('yingchuan', 'wei'), ('xiapi', 'lubu'), ('qiao', 'shu')),
        officers=(('san14-candidate-0671', 'lubu'),),
        cities=('yingchuan', 'qiao', 'xiapi'),
        people=('san14-candidate-0521', 'san14-candidate-0987', 'san14-candidate-0952', 'san14-candidate-0671'),
        note='曹操東征呂布。',
        targets=('xiapi',),
    ),
    'historical_liyang_campaign': Chapter(
        start=(202, 9), end=(203, 4),
        leaders=(('wei', 'san14-candidate-0521'), ('yuan_shang', 'san14-candidate-0034'), ('yuan_tan', 'san14-candidate-0037')),
        holdings=(('wei', 'yuan_shang'), ('beihai', 'yuan_tan'), ('dongjun', 'wei')),
        officers=(),
        cities=('dongjun', 'beihai', 'wei'),
        people=('san14-candidate-0521', 'san14-candidate-0034', 'san14-candidate-0037'),
        approaches=('dongjun', 'henei'),
        targets=('wei',),
        note='河北爭亂・曹操北攻黎陽。',
    ),
    'historical_three_visits': Chapter(
        start=(207, 9), end=(208, 7),
        leaders=(('shu', 'san14-candidate-0952'), ('liu_biao', 'san14-candidate-0953')),
        holdings=(('yiyang', 'shu'), ('xiangyang', 'liu_biao')),
        officers=(('san14-candidate-0446', 'shu'),),
        cities=('yiyang', 'xiangyang'),
        people=('san14-candidate-0952', 'san14-candidate-0446', 'san14-candidate-0440'),
        note='徐庶薦諸葛亮。',
    ),
    WUHUAN_EXPEDITION: Chapter(
        start=(207, 5), end=(207, 9),
        leaders=(('wei', CAO_CAO),), holdings=(('liaoxi', 'wei'),),
        officers=(), cities=('liaoxi', 'liucheng'),
        people=(CAO_CAO, ZHANG_LIAO, CAO_CHUN, ZHANG_HE, TIAN_CHOU),
        note='曹操北征烏桓，張遼領先鋒，曹純、張郃從征，田疇引路。',
    ),
    'historical_yizhou_campaign': Chapter(
        start=(212, 12), end=(214, 5),
        leaders=(('shu', 'san14-candidate-0952'), ('liu_zhang', 'san14-candidate-0938')),
        holdings=(('fuxian', 'shu'), ('shujun', 'liu_zhang')),
        officers=(('san14-candidate-0827', 'shu'),),
        cities=('fuxian', 'shujun', 'guanghan'),
        people=('san14-candidate-0952', 'san14-candidate-0938', 'san14-candidate-0827'),
        approaches=('fuxian', 'jiameng'),
        targets=('guanghan', 'zitong', 'baxi', 'bajun'),
        note='涪城決裂・入蜀爭奪戰。',
    ),
    'historical_xiangfan': Chapter(
        start=(219, 7), end=(219, 10),
        leaders=(('shu', 'san14-candidate-0952'), ('wei', 'san14-candidate-0521')),
        holdings=(('nanjun', 'shu'), ('xiangyang', 'wei')),
        officers=(('san14-candidate-0147', 'shu'), ('san14-candidate-0518', 'wei')),
        cities=('nanjun', 'yiyang', 'xincheng', 'xiangyang'),
        people=('san14-candidate-0147', 'san14-candidate-0518', 'san14-candidate-0952', 'san14-candidate-0521'),
        approaches=('nanjun', 'xincheng'),
        targets=('xiangyang', 'yiyang'),
        note='襄樊之戰・關羽北攻。',
    ),
    'historical_memorial': Chapter(
        start=(227, 2), end=(227, 12),
        leaders=(('shu', 'san14-candidate-0945'),),
        holdings=(('shujun', 'shu'), ('hanzhong', 'shu')),
        officers=(('san14-candidate-0440', 'shu'),),
        cities=('shujun', 'hanzhong'),
        people=('san14-candidate-0440', 'san14-candidate-0945'),
        note='諸葛亮上出師表。',
    ),
    LONGYOU_RESPONSE: Chapter(
        start=(228, 1), end=(228, 3),
        leaders=(('shu', 'san14-candidate-0945'), ('wei', 'san14-candidate-0501')),
        holdings=(('hanzhong', 'shu'), *((city, 'wei') for city in LONGYOU_CITIES)),
        officers=(('san14-candidate-0440', 'shu'),),
        cities=LONGYOU_CITIES,
        people=('san14-candidate-0440',),
        note='諸葛亮出祁山，南安、天水、安定響應蜀漢。',
    ),
    'historical_wuzhang': Chapter(
        start=(234, 2), end=(234, 8),
        leaders=(('shu', 'san14-candidate-0945'), ('wei', 'san14-candidate-0501')),
        holdings=(('hanzhong', 'shu'), ('fufeng', 'wei')),
        officers=(('san14-candidate-0440', 'shu'), ('san14-candidate-0344', 'wei')),
        cities=('hanzhong', 'fufeng'),
        people=('san14-candidate-0440', 'san14-candidate-0344'),
        approaches=('hanzhong',),
        targets=('fufeng',),
        note='諸葛亮進軍五丈原。',
    ),
    'historical_gaopingling': Chapter(
        start=(249, 1), end=(249, 1),
        leaders=(('wei', 'san14-candidate-0529'),),
        holdings=(('henan', 'wei'),),
        officers=(('san14-candidate-0344', 'wei'), ('san14-candidate-0522', 'wei')),
        cities=('henan',),
        people=('san14-candidate-0344', 'san14-candidate-0522', 'san14-candidate-0529'),
        note='高平陵之變。',
    ),
    GOGURYEO_EXPEDITION: Chapter(
        start=(244, 7), end=(245, 12),
        leaders=(('wei', 'san14-candidate-0529'), ('goguryeo', DONGCHEON)),
        holdings=(('xuantu', 'wei'), ('guonei', 'goguryeo')),
        officers=((GUANQIU_JIAN, 'wei'),), cities=('xuantu', 'guonei'),
        people=(GUANQIU_JIAN, WANG_QI, DONGCHEON),
        note='毌丘儉由玄菟出兵征高句麗，王頎參與後續追擊。',
    ),
    'historical_wei_invades_shu': Chapter(
        start=(263, 5), end=(263, 11),
        leaders=(('wei', 'san14-candidate-0503'), ('shu', 'san14-candidate-0945')),
        holdings=(('hanzhong', 'shu'), ('shujun', 'shu')),
        officers=(('san14-candidate-0406', 'wei'), ('san14-candidate-0720', 'wei')),
        cities=('fufeng', 'wudu', 'hanzhong'),
        people=('san14-candidate-0406', 'san14-candidate-0720', 'san14-candidate-0503', 'san14-candidate-0945'),
        approaches=('fufeng', 'jingzhao', 'longxi'),
        targets=('hanzhong', 'wudu'),
        note='魏軍奉詔伐蜀。',
    ),
}
