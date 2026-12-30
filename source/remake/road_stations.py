"""Historical itineraries and their independent, non-urban military posts."""
from . import grain_rotation
from . import command_books, grain_units, public_granary, route_network
from .errors import GameError
from .historic_roads import RUXU, REOPEN

# Title, ordered itinerary, gameplay landmarks. The city graph can split
# one chapter into two when a later intermediate seat has been established.
BOOK = {
 'jinniu': ('金牛道','hanzhong jiameng zitong fuxian guanghan shujun','陽平關 劍門關'),
 'chencang': ('陳倉故道','fufeng wudu hanzhong','陳倉 大散關'),
 'baoxie': ('褒斜道','fufeng hanzhong','五丈原 斜谷口 斜谷邸閣 赤岸府庫 褒谷口'),
 'ziwu': ('子午道','jingzhao hanzhong','子午谷口'),
 'tangluo': ('儻駱道','jingzhao hanzhong','周至 駱谷口 興勢圍 洋縣'),
 'yinping': ('陰平道','yinping shujun','摩天嶺 江油 綿竹'),
 'micang': ('米倉道','hanzhong baxi','米倉山'),
 'qishan': ('祁山道','hanzhong wudu tianshui','祁山堡'),
 'hanshui': ('漢水上游陸道','hanzhong xicheng shangyong','西城驛'),
 'maoniu': ('旄牛道','shujun hanjia yuexi','旄牛亭'),
 'anshang': ('安上道','shujun qianwei yuexi','安上'),
 'wuguan': ('武關道','jingzhao nanyang','藍田 商洛 武關'),
 'xiaohan': ('崤函古道','jingzhao hongnong henan','潼關 函谷關 崤山'),
 'hexi': ('河西走廊','wuwei zhangye jiuquan dunhuang','張掖驛 酒泉驛'),
 'zhongdao': ('西域中道','dunhuang xiyu yanqi qiuci shule','樓蘭 綠洲驛'),
 'xindao': ('西域新道','dunhuang cheshi yanqi qiuci','玉門關 高昌'),
 'nandao': ('西域南道','dunhuang shanshan yutian shule','陽關 于闐驛'),
 'lulong': ('盧龍塞道','yuyang liucheng','盧龍塞 平岡'),
 'coast': ('傍海道','yuyang liaoxi','濱海驛'),
 'guandu': ('白馬津・官渡・許縣軍道','dongjun chenliu yingchuan','白馬津 延津 烏巢 官渡'),
 'wanluo': ('宛洛道','nanyang henan','魯陽 伊闕'),
 'xuwan': ('許宛道','yingchuan nanyang','葉縣'),
 'zhiguan': ('軹關陘','henei hedong','軹關'),
 'taihang': ('太行陘','henei shangdang','天井關'),
 'baixing': ('白陘','henei shangdang','白陘口'),
 'fukou': ('滏口陘','wei shangdang','滏口關'),
 'jingxing': ('井陘','changshan taiyuan','井陘口'),
 'feihu': ('飛狐陘','zhongshan dai','飛狐口'),
 'puyin': ('蒲陰陘','fanyang dai','蒲陰口'),
 'jundu': ('軍都陘','yan shanggu','居庸關'),
 'ruxu': ('合肥・濡須口水陸線','hefei danyang','巢湖 濡須口'),
 'niuzhu': ('牛渚・建業軍道','hefei danyang','牛渚津'),
 'yishe': ('鄱陽・新都山道','poyang xindu','黟 歙 始新'),
 'minyue': ('閩越古道','kuaiji jianan','浙閩山口'),
 'wuyi': ('武夷山通道','poyang jianan','分水關'),
 'shanyue': ('江東山越通道','danyang xindu kuaiji','山越隘'),
 'jingxiang': ('荊湘陸路','nanjun wuling lingling guiyang','武陵驛 零陵驛'),
 'xiaohe': ('瀟賀古道','lingling linhe cangwu','萌渚嶺 臨賀津'),
 'qitian': ('騎田嶺古道','guiyang nanhai','臨武 騎田嶺'),
 'mengjin': ('孟津道','henan henei','孟津'),
 'aocang': ('敖倉轉運道','henei chenliu','敖倉'),
 'jieting': ('街亭道','tianshui fufeng','街亭'),
 'yiling': ('夷陵峽江岸道','badong yidu','三峽棧道'),
}
# Node position expressed as a fraction of the selected leg, from its
# itinerary origin. These are operational estimates, not excavated locations.
PLACEMENT={
 'jinniu':[(0,.37),(1,.45)], 'chencang':[(0,.29),(0,.41)],
 'baoxie':[(0,.12),(0,.23),(0,.38),(0,.66),(0,.87)],
 'ziwu':[(0,.18)], 'yinping':[(0,.24),(0,.61),(0,.8)],
 'tangluo':[(0,.22),(0,.35),(0,.66),(0,.82)],'qishan':[(1,.42)],
 'micang':[(0,.37)], 'maoniu':[(1,.35)],'anshang':[(1,.36)],'wuguan':[(0,.15),(0,.38),(0,.58)],
 'xiaohan':[(0,.62),(0,.89),(1,.37)],'hexi':[(0,.9),(1,.93)],
 'zhongdao':[(0,.94),(2,.47)],'xindao':[(0,.12),(0,.82)],'nandao':[(0,.14),(1,.9)],
 'lulong':[(0,.36),(0,.77)], 'guandu':[(0,.08),(0,.25),(0,.54),(0,.85)],'wanluo':[(0,.56),(0,.9)],
 'ruxu':[(0,.21),(0,.46)],'niuzhu':[(0,.74)],'yishe':[(0,.48),(0,.74),(0,.94)],
 'jingxiang':[(0,.9),(1,.9)],'xiaohe':[(0,.45),(1,.09)],'qitian':[(0,.25),(0,.38)],
}
STORE = {'斜谷邸閣','赤岸府庫','烏巢','敖倉'}


def catalog(data):
    """Resolve all chapters once, before exposing them to the map and orders."""
    from .historic_roads import NEW
    routes={}
    ids={r['id'] for r in data['travel_routes']}
    for r in data['travel_routes']:
        if r['mode']=='land' and r['id'] not in NEW:
            routes.setdefault(frozenset([r['from'],r['to']]),r)
    branches={key.split(':')[-1]:key for key in NEW}
    chapters={}
    for slug,(title,chain,labels) in BOOK.items():
        keys=chain.split()
        edges=[]
        for a,b in zip(keys,keys[1:]):
            pair=frozenset([a,b])
            if slug=='ruxu':
                edge=RUXU
            elif slug in branches and pair==frozenset(branches[slug].split(':')[:2]):
                edge=branches[slug]
            elif pair in routes:
                edge=routes[pair]['id']
            else:
                break
            if edge not in ids:
                break
            edges.append(edge)
        if len(edges)!=len(keys)-1:
            continue
        nodes=[[name,*position] for name,position in zip(labels.split(),PLACEMENT.get(slug,[(0,.5)]),strict=True)]
        chapters[slug]=dict(title=title,chain=keys,edges=edges,nodes=nodes)
    return chapters


GUARD = 100
DAILY_TURN = 2
DELIVERY = 60


def stations(data):
    """Immutable index per dated catalog. Variants share an underlying pass."""
    routes = {r['id']:r for r in data['travel_routes']}
    result = {}
    for slug,chapter in data['road_book'].items():
        for i,(name,leg,fraction) in enumerate(chapter['nodes']):
            route = routes[chapter['edges'][leg]]
            a,b = chapter['chain'][leg:leg+2]
            home = a if fraction<=.5 else b
            # A split link must not block an unrelated half of the road.
            variants = route.get('transit_variants',[])
            edges = [r['id'] for r in variants if home in (r['from'],r['to'])] or [route['id']]
            result[f'{slug}-{i}'] = dict(name=name,title=chapter['title'],home=home,route=route,
                                         edges=edges,limit=grain_units.CURRENT*(600 if name in STORE else 180))
    return result


def _active(state,site):
    r = site['route']
    return r['from'] in state.cities and r['to'] in state.cities and route_network.available(r,state.year,state.month)


def _guarded(state,key):
    return state.extension.get('strategy_council',{}).get('road_posts',{}).get(key,{})


def view(game,state):
    if not game.catalog.data.get('historic_roads'):
        return {}
    rows = {}
    for key,site in game.catalog.data['stations'].items():
        home = site['home']
        if not _active(state,site) or state.cities[home].owner!=state.player:
            continue
        r = _guarded(state,key)
        rows.setdefault(home,[]).append(dict(key=key,name=site['name'],title=site['title'],
            grain=r.get('grain',0),limit=site['limit'],guard=r.get('guard',0),
            toll=r.get('toll',False),closed=max(0,r.get('until',0)-state.turn),
            load=grain_units.amount(DELIVERY),burn=grain_units.amount(DAILY_TURN)))
    return dict(road_posts=rows)


def order(game,state,city,pool,key,op):
    site = game.catalog.data.get('stations',{}).get(key) if isinstance(key,str) else None
    if not site or site['home']!=city.id or not _active(state,site):
        raise GameError('本城無法調度這處關隘。')
    posts = pool['road_posts']
    r = dict(posts.get(key,dict(home=city.id,edges=site['edges'],grain=0,guard=0,toll=False,until=0)))
    gold = troops = grain = 0
    if op=='guard' and not r['guard']:
        gold,troops = 20,GUARD
        grain = max(0,grain_units.amount(DELIVERY)-r['grain'])
    elif op=='store' and r['grain']<site['limit']:
        grain = min(grain_units.amount(DELIVERY),site['limit']-r['grain'])
    elif op=='withdraw' and r['guard'] and r['until']<=state.turn:
        troops = -GUARD
        r['toll'] = False
    elif op=='ship' and r['grain'] and r['until']<=state.turn:
        grain = -min(grain_units.amount(DELIVERY),r['grain'],public_granary.room(game,state,city))
        if not grain:
            raise GameError('官倉已滿。')
    elif op=='toll' and r['guard'] and r['grain']:
        r['toll'] = not r['toll']
    elif op=='cut' and r['guard'] and r['grain']>=grain_units.amount(3*DAILY_TURN) and r['until']<=state.turn:
        gold,r['until'] = 30,state.turn+3
    elif op=='repair' and r['until']>state.turn:
        gold,r['until'] = 50,0
    else:
        raise GameError('關隘未駐防、缺糧或指令不適用。')
    if city.gold<gold or city.grain<grain or not 0<=city.reserves-troops<=100_000_000:
        raise GameError('請核對金、糧和預備兵。')
    command_books.spend(state,city,'strategy')
    city.gold -= gold
    city.reserves -= troops
    if grain > 0:
        grain_rotation.load(state, 'post:'+key, city, grain)
    elif grain < 0:
        grain_rotation.unload(state, 'post:'+key, city, -grain, remaining=r['grain'])
    city.grain -= grain
    r['grain'] += grain
    r['guard'] += troops
    if not r['grain']:
        r['toll'] = False
    if r['grain'] or r['guard'] or r['until']>state.turn:
        posts[key] = r
    else:
        posts.pop(key,None)


def advance(game,state,pool):
    from .strategy import report
    for r in pool['road_posts'].values():
        if r['until']<=state.turn:
            r['until'] = 0
        if r['grain'] and r['guard']:
            r['grain'] = max(0,r['grain']-grain_units.amount(DAILY_TURN))
            if not r['grain']:
                r['toll'] = False
                city = state.cities[r['home']]
                if city.owner!='neutral':
                    report(state,pool,city.owner,city.id,'post_empty')
    if (state.year,state.month,state.day)==(REOPEN[0],REOPEN[1]-1,21):
        city = state.cities.get('yuexi')
        if city and city.owner!='neutral':
            report(state,pool,city.owner,city.id,'maoniu')


def defence(state,city,edge):
    rows = state.extension.get('strategy_council',{}).get('road_posts',{})
    return 3 if any(r['home']==city and edge in r['edges'] and r['guard'] and r['grain']
                    for r in rows.values()) else 0


def toll(state,edge,before,after):
    """Divert one tenth of the earned carriage fee, once per leg payment."""
    rows = state.extension['strategy_council']['road_posts']
    for key in sorted(rows):
        r = rows[key]
        if r['toll'] and r['guard'] and r['grain'] and edge in r['edges'] and r['until']<=state.turn:
            city = state.cities[r['home']]
            if city.owner!='neutral':
                share = min(after//10-before//10,max(0,100_000_000-city.gold))
                city.gold += share
                return share
    return 0


def validate(game,state,pool,valid):
    posts = pool.get('road_posts')
    valid(game.catalog.data.get('historic_roads') and type(posts) is dict)
    for key,r in posts.items():
        s = game.catalog.data['stations'].get(key)
        valid(s and type(r) is dict and set(r)=={'home','edges','guard','grain','until','toll'})
        valid(r['home']==s['home'] and r['home'] in state.cities and r['edges']==s['edges'])
        valid(all(type(r[k]) is int for k in ('guard','grain','until')) and type(r['toll']) is bool)
        valid(r['guard'] in (0,GUARD) and 0<=r['grain']<=s['limit'] and 0<=r['until']<=state.turn+3)
        valid(not r['toll'] or r['guard'] and r['grain'])


def closures(catalog,state):
    """Generate map warnings for staffed cuts, including dated sub-sections."""
    from .march_preview import route_parts
    for key,row in state.extension.get('strategy_council',{}).get('road_posts',{}).items():
        if row['until']<=state.turn:
            continue
        site = catalog.data['stations'][key]
        for r in route_network.effective([site['route']],state.cities,state.year,state.month):
            if r['id'] in row['edges']:
                a,b = r['from'],r['to']
                parts,_ = route_parts(r,a,b)
                yield dict(id=r['id'],source=a,target=b,reason='garrison',kind='closed',
                           turns=row['until']-state.turn,post=site['name'],paths=[p['d'] for p in parts])


def defend(game,state,pool):
    """One affordable defensive deployment per threatened AI per turn."""
    attacks = {(r['target'],r['quote']['routes'][-1]['id']) for r in state.extension['travel']['marches']
               if r['kind']=='attack' and r['status']!='returning'}
    if not attacks:
        return
    acted = set()
    for key,site in game.catalog.data['stations'].items():
        home = site['home']
        if not any((home,e) in attacks for e in site['edges']) or not _active(state,site):
            continue
        city = state.cities[home]
        if (city.owner in ('neutral',state.player) or city.owner in acted or city.gold<500
                or city.grain<grain_units.amount(1000) or city.reserves<600
                or not command_books.can_spend(state,city.owner,2)):
            continue
        if any(defence(state,home,e) for e in site['edges']):
            continue
        row = pool['road_posts'].get(key)
        op = 'store' if row and row['guard'] else 'guard'
        order(game,state,city,pool,key,op)
        acted.add(city.owner)
