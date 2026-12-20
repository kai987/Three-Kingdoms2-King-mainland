"""Optional playable frontier. All economic values and paths are game estimates."""
from copy import copy, deepcopy
from functools import cached_property, lru_cache
from hashlib import sha256
from math import asin, ceil, cos, radians, sin, sqrt
import json

from .world_sites import SITES, ROUTES

WEST = 'https://zh.wikisource.org/zh-hant/後漢書/卷88'
WA = 'https://zh.wikisource.org/zh-hant/三國志/卷30'
SOUTH = 'https://zh.wikisource.org/zh-hant/梁書/卷54'
PYU = 'https://whc.unesco.org/en/list/1444/'
SOURCES = {
    'pyu': PYU, 'halin': PYU, 'ksetra': PYU,
    'shan': 'https://zh.wikisource.org/zh-hant/後漢書/卷86',
    'yediao': 'https://zh.wikisource.org/zh-hant/後漢書/卷6',
    'sidiao': 'https://zh.wikipedia.org/zh-hant/斯調國',
    'yueban': 'https://zh.wikisource.org/zh-hant/魏書/卷102',
    'oceo': 'https://whc.unesco.org/en/tentativelists/6572/',
    'funan': 'https://whc.unesco.org/en/tentativelists/6455/',
}
PORTS = frozenset(k for a,b,t,_ in ROUTES if t == 'sea' for k in (a,b))
OASES = {'qiuci','shule','yutian','yanqi','cheshi','shanshan'}
HIGHLANDS = {'wucha','wusun','shan','tsushima','gaya'}
CENTRES = {'qiuci','shule','yutian','yamatai','funan','linyi','pyu'}
# Keep stock and transit ownership independent of an uncertain ancient ruler.
def terrain(key):
    if key in HIGHLANDS:
        return 'mountain'
    return 'desert' if SITES[key][-1]=='X' and key not in OASES else 'plain'


def position(ll):
    # Namespace EQC waypoints beyond the legacy 1352-wide registration grid.
    return [round(2000+(ll[0]-72)*26,3),round((50-ll[1])*30,3)]


def km(a,b):
    u,v,x,y=map(radians, (*a,*b))
    return 12742.018*asin(sqrt(sin((y-v)/2)**2+cos(v)*cos(y)*sin((x-u)/2)**2))


def route_draw(a, b, kind, via, positions):
    """The same survey drives campaign legs, quake damage and map previews."""
    points = [position(p) for p in via]
    if kind == 'sea':
        return [dict(mode='land', points=[positions[a], points[0]]),
                dict(mode='sea', points=points),
                dict(mode='land', points=[points[-1], positions[b]])]
    return [dict(mode='land', points=[positions[a], *points, positions[b]])]


def leg(a,b,kind,via,coordinates,positions,rules):
    origin,target=coordinates[a],coordinates[b]
    speed=rules['speeds']
    sea=kind=='sea'
    mode='sea' if sea else 'land'
    draw=route_draw(a,b,kind,via,positions)
    if sea:
        land=km(origin,via[0])+km(via[-1],target)
        water=sum(km(u,v) for u,v in zip(via,via[1:]))
        days=ceil(land/speed['plain'])+ceil(water/speed['sea'])+rules['embark_days']+2
    else:
        path=[origin,*via,target]
        land=sum(km(u,v) for u,v in zip(path,path[1:]))*rules['detours'][kind]
        water=0
        days=ceil(land/speed[kind])
    return {'id':f'{a}:{b}:{mode}','from':a,'to':b,'mode':mode,'terrain':kind,
            'distance_km':round(land+water,1),'land_km':round(land,1),'sea_km':round(water,1),
            'days':max(1,days),'draw':draw,'bridge_days':0,'transfer_days':2 if sea else 0}


GATEWAYS = {k for a,b,_,_ in ROUTES for k in (a,b) if k not in SITES}


def supports(data):
    return GATEWAYS.issubset(data.get('active_cities', ())) and 'travel_rules' in data


def additions(data):
    coords=dict(data['city_coordinates'])
    positions={city['id']:city['position'] for city in data['cities']}
    cities=[]
    for key,(name,seat,note,east,north,group) in SITES.items():
        coords[key]=[east,north]
        positions[key]=position(coords[key])
        cities.append(dict(id=key,name=name,position=positions[key],terrain=terrain(key),world_site=True))
    legs=[leg(a,b,t,via,coords,positions,data['travel_rules']) for a,b,t,via in ROUTES]
    return dict(cities=cities,regional_roads=[r for r in legs if r['mode']=='land'],
                sea_routes=[r for r in legs if r['mode']=='sea'])


def configure(data,pack):
    data['full_world']=True
    data['title']+=' · 全域'
    data['city_count']+=len(SITES)
    data['cities'].extend(pack['cities'])
    for field in ('active_cities','added_city_ids'):
        data[field].extend(SITES)
    for key,(name,seat,note,east,north,group) in SITES.items():
        if key in data['initial_owners']:
            raise ValueError('Duplicate world seat '+key)
        source=WEST if group=='X' else WA if group in 'WK' else SOUTH
        source=SOURCES.get(key,source)
        data['city_history'][key]=dict(
            detail=f'{name} · {seat}（{note}）。地望有異說，地圖採候選位置。地方據點可佔領，兵糧、人口與道路為遊戲推定。',
            detail_ja=f'{name} · {seat}（{note}）。比定地の一例。占領可能な在地拠点で、兵糧・人口・経路は推定値です。',
            neutral_label=name+'（中立）',sources=[source])
        data['city_coordinates'][key]=[east,north]
        data['initial_owners'][key]='neutral'
        data['city_profiles'][key]=dict(tier='normal',label='普通城',basis='world_frontier_estimate')
        centre=key in CENTRES
        trade=key in PORTS or key in OASES
        data['initial_city_resources'][key]=dict(gold=400 if trade else 280,grain=1500 if centre else 950,
                                                 reserves=600 if centre else 300)
        data['city_income'][key]=dict(gold=26 if trade else 16,grain=65 if centre else 45,reserves=20)
        data['initial_city_development'][key]=dict(land=120 if centre else 85,industry=110 if trade else 65,
            population=24000 if centre else 9600 if trade else 5400,governance=50)
    for field,links in (('regional_roads','links'),('sea_routes','sea_links')):
        for row in pack[field]:
            ends=[row['from'],row['to']]
            data[links].append(ends)
            data[field].append(row)
            data['travel_routes'].append(row)
            data['transit_control'][row['id']]=ends
    ports=data['travel_hazards']['coastal_cities']
    ports.extend(sorted(PORTS-set(ports)))


@lru_cache(maxsize=1)
def identity(base_hash):
    # Separate the save and route caches even when the scenario ID is identical.
    rules=json.dumps([SITES,ROUTES],separators=(',',':'))
    return sha256(('world-1:'+base_hash+':'+rules).encode()).hexdigest()


def expand(base,pack):
    # The base catalog may be a lazy Pyodide entry. No second file load.
    catalog=copy(base)
    for field,descriptor in vars(type(base)).items():
        if isinstance(descriptor,cached_property):
            vars(catalog).pop(field,None)
    catalog.data=deepcopy(base.data)
    configure(catalog.data,deepcopy(pack))
    catalog.sha256=identity(base.sha256)
    catalog.data['travel_rules']['geometry_sha256']=catalog.sha256
    catalog.index_geography()
    return catalog
