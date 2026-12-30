"""District food potential. Shares are scenario parameters, not historical census data."""
from . import farmland, regional_hazards, public_works

# Percentages of the non-pastoral share: household, inland, nearshore.
SAMPLES = dict(wujun=(3,12,5), hepu=(3,4,16), zhouhu=(6,0,18), liaodong=(3,4,7),
               nanjun=(3,12,0), jianning=(5,8,0), shujun=(4,4,0), yingchuan=(4,2,0),
               wuwei=(2,1,0), shangjun=(2,2,0), danhan=(0,0,0), zhangbei=(0,0,0))
WET = frozenset(('wujun piling wuxing kuaiji linhai jianan hefei lujiang jiujiang guangling poyang yuzhang danyang chaisang '
                 'nanjun jiangxia wuchang changsha wuling yiyang hengyang xiangdong qichun nanhai hepu jiaozhi '
                 'gaoliang cangwu jiuzhen rinan funan oceo linyi').split())
HILLS = frozenset('jianning yunnan yongchang yuexi zangke zhuti nanguang xinggu wenshan hanjia'.split())
DRY = frozenset('dunhuang xihai xiping jiuquan wuwei zhangye xiyu yutian shanshan shule cheshi qiuci'.split())
ISLES = frozenset('zhouhu yizhou zhuya luzon tsushima iki yediao sidiao'.split())
# Shores with coastal resources even where the settlement has no open shipping lane.
COAST = frozenset(('liaodong liaoxi lelang daifang bohai donglai beihai langya qi donghai '
                   'guangling wujun kuaiji linhai jianan nanhai hepu gaoliang jiaozhi jiuzhen rinan '
                   'okjeo dongye gaya saro mokji baekje oceo linyi jinlin dunxun panpan langyaxiu '
                   'tamralipti anuradhapura').split()) | ISLES
HAZARDS = {
    # Household herds and fish respond independently of crop damage.
    # Each vector is (pastoral, household, inland, marine).
    'drought': ((5,2,9,0),(16,5,25,0),(35,12,50,0)),
    'flood': ((2,3,5,0),(8,10,18,0),(15,22,40,0)),
    'locust': ((2,0,0,0),(6,0,0,0),(12,0,0,0)),
    'typhoon': ((1,2,4,30),(4,6,10,65),(8,12,20,100)),
    'snow': ((10,2,8,3),(28,6,28,10),(55,15,65,25)),
    'cold': ((4,2,4,2),(12,5,15,5),(25,10,35,15)),
    'dust': ((2,1,0,0),(6,3,0,0),(12,6,0,0)),
    'hail': ((2,3,1,0),(6,8,3,0),(12,15,6,0)),
    'herd': ((10,5,0,0),(25,15,0,0),(50,30,0,0)),
    'frost': ((3,1,3,0),(8,3,10,0),(15,6,20,0)),
}


def geography(game):
    """One immutable index per dated catalog. Never derive marine yield from river ports."""
    catalog = game.catalog
    if hasattr(catalog, '_food_regions'):
        return catalog._food_regions
    rivers = set()
    for route in catalog.data['travel_routes']:
        if route['mode'] == 'river':
            rivers.update((route['from'], route['to']))
    result = {}
    for key in catalog.map_cities:
        share = farmland.GRAZING.get(key, 0)
        bird = ('waterfowl' if key in WET else 'hill_chicken' if key in HILLS else
                'mixed_fowl' if key in ('shujun','guanghan','qianwei','bajun') else 'chicken')
        household = 2 if share else 3 if key in WET else 5 if key in HILLS else 4
        inland = (0 if key in ISLES else 10 if key in WET else 1 if key in DRY else
                  6 if key in rivers else 2)
        sea = 16 if key in ISLES else 8 if key in COAST else 0
        rates = SAMPLES.get(key, (household, inland, sea))
        if share == 100:
            rates = (0,0,0)
        result[key] = (*rates, bird if rates[0] else 'pastoral')
    catalog._food_regions = result
    return result


def origins(game):
    """Public map traits include unclaimed land and do not disclose local stocks."""
    catalog = game.catalog
    if not hasattr(catalog, '_food_origins'):
        labels = {}
        for key,(home,river,sea,bird) in geography(game).items():
            pasture = farmland.GRAZING.get(key,0)
            labels[key] = [k for k,active in (
                ('cereals',pasture<100),('meat',pasture or home),(bird,home),
                ('fish',river or sea),('river_fish',river),('sea_fish',sea)) if active]
        catalog._food_origins = labels
    return catalog._food_origins


def hazards(state):
    """Aggregate the closing production month. A new month's ledger starts after meals."""
    data = regional_hazards.pool(state)
    rates = {}
    if data:
        # The regional history holds six turns. Its last entry is current
        # even while the calendar is crediting the next month.
        history = data['history']
        count = 3 if state.day == 1 and state.year*12+state.month != data['month'] else (state.day-1)//10+1
        for event in history[-count:]:
            for key, hits in event['hits'].items():
                for kind, severity in hits.items():
                    if kind not in HAZARDS:
                        continue
                    acc = rates.setdefault(key,[0]*4)
                    for i, n in enumerate(HAZARDS[kind][severity-1]):
                        acc[i] = min(100, acc[i]+n)
    return rates


def outbreak(state,key,row):
    # A local seasonal risk in the livestock simulation. It never calls
    # the campaign RNG or generates food from dead animals.
    if row['herd']<=row['protected']:
        return 0
    x = regional_hazards.roll(state.seed,state.year*12+state.month,'herd',key,limit=1000)
    return 3 if x<1 else 2 if x<4 else 1 if x<10 else 0


def share(game, state, key, total):
    from . import city_development, city_economy
    row = state.extension['city_development']['cities'][key]
    d = farmland.district(game,key,state)
    if not d.share:
        return 0
    workers, _ = city_development.field_workers(game,state,key,row['population'],city_economy.town_level(game,state,key))
    a,b = farmland._worked(d,row['cropland'],workers)
    crop, herd = farmland._rate(d, row['land'], state.month, public_works.crop_bonus(state, key))
    return total*b*herd//max(1,a*crop+b*herd)
