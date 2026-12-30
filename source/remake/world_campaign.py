"""Optional playable frontier. All economic values and paths are game estimates."""
from copy import copy, deepcopy
from functools import cached_property, lru_cache
from dataclasses import replace
from hashlib import sha256
from math import asin, ceil, cos, radians, sin, sqrt
import json

from . import grain_units, plateau_march
from .world_sites import SITES as ORIGINAL_SITES, ROUTES as ORIGINAL_ROUTES
from . import southern_xiongnu, silk_courts, silk_road, india, rim_sites, xiyu, zhouhu, mahan
from .world_bridges import BRIDGE_DAYS

from .frontier_openings import OPENINGS, SEATS

WORLD_VERSION = 14

# Never insert between the saved sites: role numbers are derived from order.
V7_SITES = {**ORIGINAL_SITES, **rim_sites.SITES}
V9_SITES = {**V7_SITES, 'zhouhu': zhouhu.SITE}
V11_SITES = {**V9_SITES, **india.SITES}
SITES = {**V11_SITES, **silk_road.SITES}
V7_ALL_ROUTES = ORIGINAL_ROUTES + rim_sites.ROUTES
ALL_ROUTES = V7_ALL_ROUTES + [zhouhu.ROUTE] + india.ROUTES + silk_road.ROUTES + [mahan.ROUTE]
XIYU_ROUTES = tuple(row for row in ALL_ROUTES if 'xiyu' in row[:2])
BACTRIA = frozenset(('balkh', 'emshi', 'termez', 'dalverzin'))
LATE_OPENING = 249  # scenario cut, not a claim about a precise conquest date
RIM = frozenset(rim_sites.SITES)
WEST = 'https://zh.wikisource.org/zh-hant/後漢書/卷88'
WA = 'https://zh.wikisource.org/zh-hant/三國志/卷30'
SOUTH = 'https://zh.wikisource.org/zh-hant/梁書/卷54'
PYU = 'https://whc.unesco.org/en/list/1444/'
PLATEAU = frozenset(('huangzhong','liangshao','zhangzhung'))
GANGES = frozenset(('saketa','kausambi','pataliputra','campa'))
ARCHIVED_ROUTES = [r for r in ALL_ROUTES if r[:2] == ['mathura','tamralipti']]
V7_ROUTES = [r for r in V7_ALL_ROUTES if r not in ARCHIVED_ROUTES]
V9_ROUTES = V7_ROUTES + [zhouhu.ROUTE]
V11_ROUTES = V9_ROUTES + india.ROUTES
V12_ROUTES = V11_ROUTES + silk_road.ROUTES
ROUTES = V12_ROUTES + [mahan.ROUTE]
V6_ROUTES = [r for r in ORIGINAL_ROUTES if r not in ARCHIVED_ROUTES]
GANGES_ROUTES = [r for r in V6_ROUTES if not PLATEAU.intersection(r[:2])]
OLD_ROUTES = [r for r in ORIGINAL_ROUTES if not (GANGES | PLATEAU).intersection(r[:2])]
SOURCES = {
    'huangzhong':'https://zh.wikisource.org/wiki/後漢書/卷87',
    'liangshao':'https://zh.wikisource.org/zh-hant/三國志/卷16',
    'zhangzhung':'https://www.xizang.gov.cn/xwzx_406/bmkx/201812/t20181216_20407.html',
    **dict.fromkeys(GANGES, 'https://depts.washington.edu/silkroad/exhibit/kushans/essay.html'),
    'mathura': 'https://www.metmuseum.org/essays/kushan-empire-ca-second-century-b-c-third-century-a-d',
    'taxila': 'https://whc.unesco.org/en/list/139/',
    'madurai': 'https://www.incredibleindia.gov.in/en/tamil-nadu/madurai',
    'tamralipti': 'https://en.banglapedia.org/index.php/Tamralipti',
    'anuradhapura': 'https://whc.unesco.org/en/list/200/',
    'pyu': PYU, 'halin': PYU, 'ksetra': PYU,
    'shan': 'https://zh.wikisource.org/zh-hant/後漢書/卷86',
    'yediao': 'https://zh.wikisource.org/zh-hant/後漢書/卷6',
    'sidiao': 'https://zh.wikipedia.org/zh-hant/斯調國',
    'yueban': 'https://zh.wikisource.org/zh-hant/魏書/卷102',
    'oceo': 'https://whc.unesco.org/en/tentativelists/6572/',
    'funan': 'https://whc.unesco.org/en/tentativelists/6455/',
}
# Opening commerce tiers are fixed independently of additional anchorages.
PORTS = frozenset(k for a,b,t,_ in ROUTES if t == 'sea' for k in (a,b))
OPENING_PORTS = frozenset(k for a,b,t,_ in V12_ROUTES if t == 'sea' for k in (a,b))
OASES = {'qiuci','shule','yutian','yanqi','cheshi','shanshan'}
HIGHLANDS = PLATEAU | {'wucha','wusun','shan','tsushima','gaya'}
CENTRES = {'qiuci','shule','yutian','yamatai','funan','linyi','pyu'}
# Keep stock and transit ownership independent of an uncertain ancient ruler.
# Only contemporary or approximated political units, not modern nation states.
# The western commander's office is an administrative garrison, not a kingdom.
PENINSULA = frozenset(k for k,v in SITES.items() if v[-1]=='P')
EXTRA = PENINSULA | frozenset(k for k,v in SITES.items() if v[-1] in ('N','S','H'))
PARENT = {**dict.fromkeys(GANGES,'taxila'),'oceo':'funan','ksetra':'pyu','halin':'pyu','east_xianbei':'danhan','mathura':'taxila'}
POLITIES = {'pyu':'驃城邦','danhan':'鮮卑','taxila':'貴霜','madurai':'潘地亞',
            'anuradhapura':'獅子國','tamralipti':'耽摩栗底港','xiyu':'西域長史府'}
PARENT.update({**dict.fromkeys(BACTRIA - {'balkh'}, 'balkh'),
               **dict.fromkeys(('purusa','nagara','kapisa','kabul'), 'taxila'),
               'khovd':'selenga', 'orkhon':'selenga', 'tuul':'zhangbei', 'kerulen':'zhangbei'})
POLITIES.update(zhangbei='代北鮮卑', selenga='北丁令', balkh='貴霜沙王國')
SOURCES.update({key: WA if row[-1]=='N' else 'https://www.iranicaonline.org/articles/kushanshahs-01/'
                for key,row in rim_sites.SITES.items()})
CENTRES.update(('purusa','balkh','selenga','zhangbei'))
HIGHLANDS = HIGHLANDS | {'kabul','kapisa','khovd'}
OASES.update(BACTRIA | {'purusa','nagara'})
# Approximate opening cut, never a forced conquest in an ongoing campaign.
ANDHRA_OPENING = 225
POLITIES.update(ujjain='西薩特拉普', paithan='百乘', vijayapuri='案達羅甘蔗王朝')
CENTRES.update(india.SITES)
SOURCES.update(ujjain='https://www.britishmuseum.org/collection/term/AUTH240989',
               paithan='https://gazetteers.maharashtra.gov.in/en/ancient-bay/',
               vijayapuri='https://doi.org/10.1002/9781119399919.eahaa00511')
CENTRES.update(silk_road.SITES)
OASES.update(silk_road.SITES)
LATE_OWNERS = {k:'realm_'+PARENT.get(k,k) for k in SITES}
LATE_OWNERS['merv'] = 'realm_sasan'
MIDDLE_OWNERS = {**LATE_OWNERS, **dict.fromkeys(BACTRIA, 'realm_taxila')}
TRANSITION_OWNERS = {**MIDDLE_OWNERS, 'vijayapuri':'realm_paithan'}
OWNERS = {**TRANSITION_OWNERS, 'merv':'realm_arsacid'}
REALMS = frozenset(LATE_OWNERS.values()) | {'realm_arsacid'}
# Stable game roles. Never silently reassign an existing historical person.
ROLES = {key:1084+2*i for i,key in enumerate(ORIGINAL_SITES)}
# Reserve the entire classic table. The Runan story uses 1199 for Cai Yang.
ROLES.update({key:1200+2*i for i,key in enumerate(rim_sites.SITES)})
ROLES['zhouhu'] = max(ROLES.values())+2
for key in india.SITES:
    ROLES[key] = max(ROLES.values())+2
# The v11 steppe actors occupy 1236 and 1237.
ROLES.update({k:1238+2*i for i,k in enumerate(silk_road.SITES)})


def protected(owner, destination):
    # Map membership stays fixed across conquests. No test of dynasty or ethnicity.
    return owner in REALMS and destination not in SITES


def stock(key, *, legacy=False):
    if not legacy:
        return OPENINGS[key].stocks()
    center = key in CENTRES or key in ('taxila','mathura','madurai','anuradhapura','danhan','buyeo')
    trade = key in OPENING_PORTS or key in OASES
    return dict(gold=850 if trade else 680,grain=4200 if center else 2800,
                reserves=800 if center else 450)


def garrison(key, *, legacy=False):
    if legacy:
        return (1850,950) if stock(key, legacy=True)['reserves']==800 else (740,460)
    row = OPENINGS[key]
    return row.chief, row.guard


def realm_preview(sites=SITES, owners=OWNERS):
    from .map_presentation import frontier_colors
    # Append new colours without reassigning older realm flags.
    order = sorted(REALMS, key=lambda k:(k[6:] in silk_courts.COURTS,k[6:] in india.SITES,k=='realm_zhouhu',k[6:] in RIM,k[6:] in PLATEAU,k))
    colors = dict(frontier_colors(tuple(order)))
    factions, resources = [], {}
    for key,(name,*_) in sites.items():
        owner = owners[key]
        if key in silk_road.SITES:
            culture = owner.removeprefix('realm_')
            title, flag, captain, _ = silk_courts.COURTS[culture]
            factions.append(dict(id=owner, name=title, world_realm=True, color=colors[owner],
                                 captain=captain, city=key, standard=[flag,0,1], initial_officers=0,
                                 ruler_person_id='world-'+culture+'-chief'))
        elif owner == 'realm_'+key:
            title = POLITIES.get(key,name)
            if key=='paithan' and owners['vijayapuri']!=owner:
                title = '派坦地方勢力'
            factions.append(dict(id=owner, name=title, world_realm=True, color=colors[owner],
                                 captain=rim_sites.OFFICERS[key][0] if key in RIM else name+'主', city=key,
                                 standard=[title[0],0,1], initial_officers=0,
                                 ruler_person_id='world-'+key+'-chief'))
        totals=resources.setdefault(owner,dict(gold=0,grain=0,reserves=0,troops=0,cities=0))
        totals['cities']+=1
        totals['troops']+=sum(garrison(key))
        for field,value in stock(key).items():
            totals[field]+=value*(grain_units.CURRENT if field=='grain' else 1)
    counts={k:2*v['cities'] for k,v in resources.items()}
    for row in factions:
        row['initial_officers']=counts[row['id']]
    return dict(factions=factions,faction_colors={k:colors[k] for k in counts},
                initial_owners={key:owners[key] for key in sites},faction_resources=resources,
                faction_officers=counts)


def role_profile(person, i, classic, *, western=False):
    if classic:
        return dict(health_max=80,martial_strength=68+6*i,intellect=72-7*i,virtue=65,
                    terrain_affinity=2,source_stats={},basis={})
    # Stable individual rolls. No culture, title change or scenario multiplier.
    # Keep the v1 profiles stable. Separate seed for the western roster
    # to avoid duplicating Taxila's guard in the Khwarazm court.
    namespace='silk-v1:' if western else 'officer-v1:'
    roll=sha256((namespace+person).encode()).digest()
    return dict(health_max=70+roll[0]%25, martial_strength=55+6*i+roll[1]%27,
                intellect=61-6*i+roll[2]%25, virtue=50+roll[3]%31,
                terrain_affinity=roll[4]%3,source_stats={},basis={})


def staff(data, key, classic=False, *, legacy=False):
    name=SITES[key][0]
    year=data['start_year']
    for i,amount in enumerate(garrison(key, legacy=legacy)):
        owner=data['initial_owners'][key]
        culture=owner[6:] if key=='merv' else key
        chief=i==0 and owner=='realm_'+culture
        ident=ROLES[key]+i
        person='world-'+culture+('-guard' if i else '-chief')
        label=name+('主' if chief else '守' if i==0 else '尉')
        if key=='xiyu' and 'xiyu_station' in data:
            label=('西域長史','西域戍尉')[i]
        if key in RIM:
            label=rim_sites.OFFICERS[key][i]
        if culture in silk_courts.COURTS:
            label=silk_courts.COURTS[culture][2+i]
        data['people'].append(dict(person_id=person,name=label,runtime_id=ident,
            birth_year=year-30-i,service_year=year,death_year=year+45-i,
            chronology_basis='world_role_game_estimate',portrait_policy='generic_placeholder' if classic else 'generated',
            profile=role_profile(person,i,classic,western=key in silk_road.SITES)))
        data['initial_officers'].append(dict(person_id=person,city=key,troops=amount,ruler=chief,
                                             resolve_death_year=False))
        data['appearance_windows'][person]=[]
        data['equipment_initial'][person]=dict(weapon_id=0,armor_id=0,basis='world_role_game_estimate')
        if chief:
            data['faction_rulers'][owner]=ident
        if not i:
            data['initial_governors'][key]=dict(person_id=person,source=data['city_history'][key]['sources'][0])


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
    route_id=f'{a}:{b}:{mode}'
    bridges=BRIDGE_DAYS.get(route_id,rim_sites.CROSSINGS.get(route_id,0))
    return {'id':route_id,'from':a,'to':b,'mode':mode,'terrain':kind,
            'distance_km':round(land+water,1),'land_km':round(land,1),'sea_km':round(water,1),
            'days':max(1,days)+bridges,'draw':draw,'bridge_days':bridges,'transfer_days':2 if sea else 0}


GATEWAYS = {k for a,b,_,_ in ROUTES for k in (a,b) if k not in SITES}


def supports(data):
    return GATEWAYS.issubset(data.get('active_cities', ())) and 'travel_rules' in data


def xiyu_opening(data):
    """Use the opening court, never the live date or the lord controlling Dunhuang."""
    date=data['start_year']*100+data['start_month']
    early=date<xiyu.CUT
    # The 279 opening retains the original wei slot for Sima Yan's Jin court.
    court='han' if early else 'wei'
    owner=court if court in data['faction_rulers'] else 'realm_xiyu'
    return ('liuzhong' if early else 'haitou'),owner


def station_history(era):
    if era=='liuzhong':
        zh='柳中城（今新疆鄯善縣魯克沁一帶）。東漢班勇為西域長史，屯柳中。漢末實控未詳，無漢廷的劇本以留守軍代表。'
        ja='柳中城（現在の新疆シャンシャン県ルクチン付近）。後漢の西域長史班勇が駐屯。漢末の実効支配は不明で、漢廷のないシナリオでは守備隊が駐屯します。'
    else:
        zh='海頭城（劇本名）。魏晉長史府駐地取今新疆若羌縣羅布泊西北岸的樓蘭故城（LA），扼西域南道與中道。考古所稱海頭古城（LK）另在西南。'
        ja='海頭城（シナリオ上の名称）。魏晋の長史府は南道と中道を扼するロプノール北西岸の楼蘭故城（LA）に置きました。考古学でいう海頭古城（LK）はその南西の別の遺跡です。'
    return dict(detail='西域長史府 · '+zh+'《三國志》載黃初三年二月鄯善、龜茲、于闐遣使奉獻。劇本以此月劃分治所，遷治確月未詳。朝貢諸國各自立治。駐軍及道路為推定。',
                detail_ja='西域長史府 · '+ja+'『三国志』に黄初三年二月、鄯善・亀茲・于闐が使節を派遣したとあります。移転の正確な時期は不明で、この月をシナリオの区切りとしました。朝貢諸国は別勢力です。駐兵と道筋は推定です。',
                neutral_label='西域長史府（中立）',
                sources=[WEST,'https://zh.wikisource.org/zh-hant/三國志/卷02',
                         'https://www1.ihp.sinica.edu.tw/storage/w2_file/4664FgNcByp.pdf',
                         'https://zh.wikipedia.org/wiki/西域长史府',
                         'https://www.thepaper.cn/newsDetail_forward_10488439'])


def station_pack(era, legs, rules):
    # Only four roads differ. Compile each variant once per immutable world pack.
    from . import survey_march
    seat,east,north=xiyu.STATIONS[era]
    point=position([east,north])
    roads={}
    for key,profile in xiyu.MEASURED[era].items():
        row=roads[key]=deepcopy(legs[key])
        row['xiyu_station']=era
        survey_march.price(row,*profile,rules)
        row['draw'][0]['points'][0 if row['from']=='xiyu' else -1]=point
    return dict(seat=seat,position=point,roads=roads,speed=rules['speeds']['desert'],history=station_history(era))


def apply_station(data,pack,sites):
    era,owner=xiyu_opening(data)
    data['xiyu_station']=era
    station=pack['stations'][era]
    seat,east,north=xiyu.STATIONS[era]
    sites['xiyu']=['西域長史府',seat,'西域駐地',east,north,'X']
    next(row for row in pack['cities'] if row['id']=='xiyu').update(position=station['position'],name=seat)
    # A lab opening may carry a different speed table than the shared preview.
    if data['travel_rules']['speeds']['desert']!=station['speed']:
        from . import survey_march
        for key,row in station['roads'].items():
            survey_march.price(row,*xiyu.MEASURED[era][key],data['travel_rules'])
    pack['regional_roads']=[station['roads'].get(r['id'],r) for r in pack['regional_roads']]
    pack['initial_owners']['xiyu']=owner
    if owner!='realm_xiyu':
        pack['factions']=[f for f in pack['factions'] if f['id']!='realm_xiyu']
    else:
        next(f for f in pack['factions'] if f['id']==owner)['captain']='西域長史'


def additions(data, routes=ROUTES, sites=SITES, *, altitude=True):
    coords=dict(data['city_coordinates'])
    positions={city['id']:city['position'] for city in data['cities']}
    cities=[]
    for key,(name,seat,note,east,north,group) in sites.items():
        coords[key]=[east,north]
        positions[key]=position(coords[key])
        label = SEATS[key][0] if key in SEATS else name
        cities.append(dict(id=key,name=label,position=positions[key],terrain=terrain(key),world_site=True,
                           tier=OPENINGS[key].tier))
        if key in RIM:
            cities[-1]['rim_kind']=rim_sites.KINDS[key]
    legs=[leg(a,b,t,via,coords,positions,data['travel_rules']) for a,b,t,via in routes]
    if altitude:
        for road in legs:
            plateau_march.configure(road,data['travel_rules']['speeds']['mountain'])
            measurement=india.MEASURED.get(road['id']) or silk_road.MEASURED.get(road['id'])
            if road['id']=='mokji:zhouhu:sea':
                measurement=mahan.MEASURED
            if measurement:
                from .survey_march import price
                price(road,*measurement,data['travel_rules'])
    # Register old polylines for resumed marches, never as new-game options.
    keep_archive=any(routes is prior for prior in (ROUTES,V12_ROUTES,V11_ROUTES,V9_ROUTES,V7_ROUTES,V6_ROUTES))
    archived = [leg(a,b,t,via,coords,positions,data['travel_rules'])
                for a,b,t,via in ARCHIVED_ROUTES] if keep_archive else []
    dated = {}
    if sites is SITES or sites is V11_SITES or sites is V9_SITES or sites is V7_SITES:
        # Reuse the common political summaries and short station variants.
        dated = dict(late_year=LATE_OPENING, late=realm_preview(sites,LATE_OWNERS))
    if sites is SITES:
        dated.update(transition_year=silk_courts.SUCCESSION, transition=realm_preview(sites,TRANSITION_OWNERS))
    if sites is SITES or sites is V11_SITES:
        dated.update(middle_year=ANDHRA_OPENING, middle=realm_preview(sites,MIDDLE_OWNERS))
    if sites is SITES or sites is V11_SITES or sites is V9_SITES:
        approaches={r['id']:r for r in legs if 'xiyu' in (r['from'],r['to'])}
        dated['stations']={key:station_pack(key,approaches,data['travel_rules']) for key in xiyu.STATIONS}
    return dict(cities=cities,**realm_preview(sites),**dated,archived_roads=archived,
                regional_roads=[r for r in legs if r['mode']=='land'],
                sea_routes=[r for r in legs if r['mode']=='sea'])


def configure(data,pack,legacy=False):
    version = legacy or WORLD_VERSION
    excluded = excluded_sites(legacy)
    sites={k:v for k,v in SITES.items() if k not in excluded}
    if version>=7 and data['start_year']>=pack['late_year']:
        pack.update(pack['late'])
    elif version>=10 and data['start_year']>=pack['middle_year']:
        pack.update(pack['middle'])
    elif version>=12 and data['start_year']>=pack['transition_year']:
        pack.update(pack['transition'])
    if version>=12:
        data['silk_court']=pack['initial_owners']['merv'][6:]
    if version>=13:
        # tools/shore/markets.py checks this sole additional pair in all openings.
        data['additional_market_borders']=mahan.MARKETS
    if version>=9:
        apply_station(data,pack,sites)
    if version<7:
        pack['cities']=[c for c in pack['cities'] if c['id'] in sites]
        for field in ('regional_roads','sea_routes'):
            pack[field]=[r for r in pack[field] if r['from'] not in excluded and r['to'] not in excluded]
            if legacy in (3,4,5,6):
                continue
            for row in pack[field]:
                row['days']-=row['bridge_days']
                row['bridge_days']=0
    if legacy is not True:
        data['factions'].extend(r for r in pack['factions'] if r['city'] in sites)
        data['officer_count']+=2*len(sites)
    data['full_world']=True
    data['title']+=' · 全域'
    data['city_count']+=len(sites)
    data['cities'].extend(pack['cities'])
    for field in ('active_cities','added_city_ids'):
        data[field].extend(sites)
    for key,(name,seat,note,east,north,group) in sites.items():
        if key in data['initial_owners']:
            raise ValueError('Duplicate world seat '+key)
        source=WEST if group=='X' else WA if group in 'WKNP' else SOUTH
        source=SOURCES.get(key,source)
        if key in SEATS:
            seat,source = SEATS[key]
        note_ja=note
        if key=='yanqi':
            note_ja='『後漢書』では南河城、『漢書』では員渠城。位置は推定'
            note='《後漢書》作南河城，《漢書》作員渠城，城址推定'
        if key=='okjeo':
            note_ja='旧玄菟郡の治所。東沃沮の諸邑を代表し、統一王都ではない'
            note='漢玄菟郡舊治，東沃沮諸邑代表點，並無統一王都'
        data['city_history'][key]=dict(
            detail=f'{name} · {seat}（{note}）。地望有異說，地圖採候選位置。地方據點可佔領，兵糧、人口與道路為遊戲推定。',
            detail_ja=f'{name} · {seat}（{note_ja}）。比定地の一例。占領可能な在地拠点で、兵糧・人口・経路は推定値です。',
            neutral_label=name+'（中立）',sources=[source])
        if key in silk_road.SITES:
            data['city_history'][key]=silk_courts.history(key)
        if key=='xiyu' and version>=9:
            data['city_history'][key]=pack['stations'][data['xiyu_station']]['history']
        if key in ('paithan','vijayapuri'):
            history = data['city_history'][key]
            history['detail']+=' 225 年起的劇本以勝利城代表案達羅甘蔗王朝，西部派坦改列地方勢力。分期、界線均為推定。'
            history['detail_ja']+=' 225年以降のシナリオでは勝利城をイクシュヴァーク朝、西のパイタンを地方勢力とする。年代・境界は推定。'
        if version>=13 and key in ('mokji','zhouhu'):
            history=data['city_history'][key]
            history['detail']+=' 《三國志·魏書·東夷傳》載州胡與韓通市。馬韓西南海岸由目支代表，港址、島間航線與三韓分界為推定。'
            history['detail_ja']+=' 『三国志』魏書東夷伝は州胡と韓の交易を伝える。馬韓西南岸を目支が代表し、港・島伝いの航路と三韓の境界は推定。'
            history['sources'].append('https://zh.wikisource.org/wiki/三國志/卷30')
        if key == 'zhouhu':
            history=data['city_history'][key]
            if version>=13:
                history['detail']+=' 濟州島比定及州胡獨立勢力為推定。'
                history['detail_ja']+=' 済州島への比定と独立勢力の設定は推定。'
            else:
                history['detail']+=' 《三國志》記州胡乘船往來韓中。濟州島為候選地，港址、航路與獨立勢力均為推定。'
                history['detail_ja']+=' 『三国志』に韓との交易の記録がある。済州島への比定、港、航路と独立勢力の設定は推定。'
            history['sources'].append('https://encykorea.aks.ac.kr/Article/E0058815')
        if key in RIM:
            history=data['city_history'][key]
            if group=='X':
                raw=rim_sites.SURVEY[key]
                history['sources'].insert(0,'https://pleiades.stoa.org/places/'+raw)
            history['detail']+=(' 以季節營地代表活動區，曲線為遊戲分區。' if group=='N'
                                else ' 249 年起的新劇本將大夏四城分列貴霜沙，確切年代與範圍未定。')
            history['detail_ja']+=(' 季節営地と活動域を仮定。' if group=='N'
                                   else ' 249年以降のシナリオでバクトリア四都市をクシャーンシャー領とした。')
        if key in PLATEAU:
            data['city_history'][key]['detail']+=(' 阿里古墓為文化區線索，象雄王都與年代未定。' if key=='zhangzhung'
                else ' 羌部活動區按河谷推定，兩部的獨立建制為遊戲設計。')
            data['city_history'][key]['detail_ja']+=(' ガリの遺跡から推定した文化圏。王都と年代は未確定です。' if key=='zhangzhung'
                else ' 羌の活動域を河谷に仮置きしました。独立勢力としての扱いはゲーム上の設定です。')
        if key in GANGES:
            data['city_history'][key]['detail']+=' 拉巴塔克銘文所列地名。沿用貴霜勢力為劇本推定，並非各年實控記錄。'
            data['city_history'][key]['detail_ja']+=' ラバータク碑文の地名。各年代のクシャーナ朝所属はゲーム上の推定です。'
        if legacy is not True:
            data['city_history'][key]['detail']+=' 守臣與君長為遊戲配置的職位，並非考定人名。'
            data['city_history'][key]['detail_ja']+=' 君長と守将はゲーム上の役職名です。'
        data['city_coordinates'][key]=[east,north]
        data['initial_owners'][key]='neutral'
        data['city_profiles'][key]=dict(tier='normal',label='普通城',basis='world_frontier_estimate')
        if key in RIM and group=='N':
            data['city_profiles'][key].update(label='季節營地',basis='pastoral_camp_estimate')
        if OPENINGS[key].tier=='large' and (version>=14 or key=='purusa'):
            data['city_profiles'][key].update(tier='large',label='大城')
        if version>=14:
            opening = OPENINGS[key]
            data['city_income'][key] = opening.income()
            data['initial_city_development'][key] = opening.development()
        else:
            centre=key in CENTRES
            trade=key in OPENING_PORTS or key in OASES
            data['city_income'][key]=dict(gold=26 if trade else 16,grain=65 if centre else 45,reserves=20)
            data['initial_city_development'][key]=dict(land=120 if centre else 85,industry=110 if trade else 65,
                population=24000 if centre else 9600 if trade else 5400,governance=50)
        if legacy is True:
            data['initial_city_resources'][key]=dict(gold=400 if trade else 280,grain=1500 if centre else 950,
                                                     reserves=600 if centre else 300)
        else:
            data['initial_owners'][key]=pack['initial_owners'][key]
            data['initial_city_resources'][key]=stock(key, legacy=version<14)
            staff(data,key,classic=legacy==2, legacy=version<14)
    for field,links in (('regional_roads','links'),('sea_routes','sea_links')):
        for row in pack[field]:
            ends=[row['from'],row['to']]
            data[links].append(ends)
            data[field].append(row)
            data['travel_routes'].append(row)
            data['transit_control'][row['id']]=ends
    ports=data['travel_hazards']['coastal_cities']
    ports.extend(sorted({k for r in pack['sea_routes'] for k in (r['from'],r['to'])}-set(ports)))


def excluded_sites(legacy):
    if not legacy or legacy>=12:
        return frozenset()
    added = frozenset(silk_road.SITES)
    if legacy in (10,11):
        return added
    added |= frozenset(india.SITES)
    if legacy in (8,9):
        return added
    return added | {'zhouhu'} | (_older_exclusions(legacy) if legacy!=7 else set())


def _older_exclusions(legacy):
    if legacy in (5,6):
        return RIM
    if legacy==4:
        return PLATEAU | RIM
    if legacy==3:
        return GANGES | PLATEAU | RIM
    if legacy==2:
        return PENINSULA | GANGES | PLATEAU | RIM
    return EXTRA | RIM if legacy else ()


@lru_cache(maxsize=128)
def identity(base_hash,legacy=False):
    version=1 if legacy is True else legacy or WORLD_VERSION
    digest=sha256(f'world-{version}:{base_hash}:'.encode())
    digest.update(_world_settings(version))
    return digest.hexdigest()


@lru_cache(maxsize=WORLD_VERSION)
def _world_settings(version):
    # Immutable per revision. All chapters share the serialized geography.
    # Dict order and the original bridge schedule are part of each save ID.
    legacy=True if version==1 else False if version==WORLD_VERSION else version
    excluded=excluded_sites(legacy)
    sites={k:v for k,v in SITES.items() if k not in excluded}
    routes=ROUTES
    if legacy==12:
        routes=V12_ROUTES
    elif legacy in (10,11):
        routes=V11_ROUTES
    elif legacy in (8,9):
        routes=V9_ROUTES
    elif legacy==7:
        routes=V7_ROUTES
    elif legacy in (5,6):
        routes=V6_ROUTES
    elif legacy and legacy<12:
        source=GANGES_ROUTES if legacy==4 else OLD_ROUTES
        routes=[r for r in source if not excluded.intersection(r[:2])]
    settings=[sites,routes]
    if version>=2:
        settings.extend([{k:OWNERS[k] for k in sites},{k:ROLES[k] for k in sites}])
    if version>=3:
        active={(a,b) for a,b,_,_ in routes}
        settings.append({k:v for k,v in BRIDGE_DAYS.items() if tuple(k.split(':')[:2]) in active})
    if version>=6:
        settings.extend([plateau_march.HEIGHTS,plateau_march.SPEED,plateau_march.THRESHOLDS])
    if version>=7:
        settings.extend([LATE_OPENING,{k:LATE_OWNERS[k] for k in sites},rim_sites.OFFICERS,rim_sites.CROSSINGS,rim_sites.KINDS])
    if version>=8:
        settings.append(zhouhu.MEASURED)
    if version>=9:
        settings.extend([xiyu.CUT,xiyu.STATIONS,xiyu.MEASURED])
    if version>=10:
        settings.extend([ANDHRA_OPENING,{k:MIDDLE_OWNERS[k] for k in sites},india.MEASURED,india.NORMALS])
    if version>=11:
        settings.append(southern_xiongnu.PEOPLE)
    if version>=12:
        settings.extend([silk_courts.SUCCESSION,silk_courts.COURTS,silk_road.MEASURED,silk_road.NORMALS])
    if version>=13:
        settings.extend([mahan.MEASURED,mahan.MARKETS])
    if version>=14:
        settings.extend([SEATS, OPENINGS, {k:v.income() for k,v in OPENINGS.items()}])
    return json.dumps(settings,separators=(',',':')).encode()


def expand(base,pack,legacy=False):
    # All pre-V13 worlds predate these mainland seats. Restore the original
    # graph and digest together, including direct legacy replay construction.
    if legacy == 13 and base.data.get('chencang_road'):
        from .campaign import Catalog
        base = Catalog(base.path, playable=True, previous_roads=True)
    if legacy and legacy<13 and (base.data.get('diannong_seats') or base.data.get('chencang_road')):
        from .campaign import Catalog
        base = Catalog(base.path, playable=True, previous_seats=True)
    catalog=copy(base)
    for field,descriptor in vars(type(base)).items():
        if isinstance(descriptor,cached_property):
            vars(catalog).pop(field,None)
    catalog.data=deepcopy(base.data)
    if legacy==12:
        pack=additions(base.data,V12_ROUTES,SITES)
    elif legacy in (10,11):
        pack=additions(base.data,V11_ROUTES,V11_SITES)
    elif legacy in (8,9):
        pack=additions(base.data,V9_ROUTES,V9_SITES)
    elif legacy==7:
        pack=additions(base.data,V7_ROUTES,V7_SITES)
    elif legacy in (5,6):
        pack=additions(base.data,V6_ROUTES,ORIGINAL_SITES,altitude=legacy==6)
    elif legacy and legacy<12:
        # Recreate the original officer counts as well as the route schedule.
        omitted=PLATEAU if legacy==4 else PLATEAU | GANGES
        sites={k:v for k,v in ORIGINAL_SITES.items() if k not in omitted}
        pack=additions(base.data, GANGES_ROUTES if legacy==4 else OLD_ROUTES, sites)
    else:
        pack=deepcopy(pack)
    version = legacy or WORLD_VERSION
    configure(catalog.data,pack,legacy)
    if version>=11:
        southern_xiongnu.configure(catalog.data)
    if version>=6:
        catalog.data['plateau_march']=True
    if version>=7:
        # The original 1,200-slot table ends inside the new garrison IDs.
        cap=max(catalog.rules.runtime_capacity,max(ROLES[k] for k in catalog.data['active_cities'] if k in ROLES)+2)
        if version>=11:
            cap=max(cap,max(v[0] for v in southern_xiongnu.PEOPLE.values())+1)
        catalog.data['rules']['runtime_capacity']=cap
        catalog.rules=replace(catalog.rules,runtime_capacity=cap)
    catalog.index_people()
    catalog.sha256=identity(base.sha256,legacy)
    catalog.data['travel_rules']['geometry_sha256']=catalog.sha256
    catalog.index_geography()
    return catalog
