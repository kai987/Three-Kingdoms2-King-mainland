"""Opt-in dated road graph. Never mutate a cached survey or an old save."""
from copy import copy
from functools import cached_property
from hashlib import sha256

from . import survey_march
from .historic_survey import DIGEST, ROADS, RIVER

TANGLUO = 'hanzhong:jingzhao:tangluo'
MAONIU = 'hanjia:yuexi:maoniu'
RUXU = 'hefei:danyang:ruxu:river'
# Zhang Ni served in Yuexi in 239–254. The midpoint is a simulation boundary.
REOPEN = (246, 7)
SAMPLES = {(k, round(row[0]*1000), row[3]): samples for k,(row,samples) in ROADS.items()}
REALIGNED = {'baxi:hanzhong:land','hanzhong:jingzhao:ziwu'}
NEW = tuple(key for key in ROADS if key not in REALIGNED)
VIA = {'wuguan': ['nanxiang'], 'qitian': ['shixing']}
DESERT = ('xindao','nandao')


def identity(parent):
    return sha256(f'{parent}:historic-roads-1:{DIGEST}:{REOPEN}:{VIA}:{RIVER}'.encode()).hexdigest()


def river(data):
    # Period-correct access to the existing Danyang landing. A single embarkation.
    dock = '1218.007' if (data['start_year'],data['start_month']) >= (221,7) else '1215.24'
    access = [RIVER['access'], RIVER['docks'][dock]]
    water = [['river', *p] for p in RIVER['wet']]
    reaches = [dict(reach_id=reach, river_id=river, name_tc=name, name_ja=name,
                    downstream_from='hefei', speed_key=speed)
               for reach,river,name,speed in [('ruxu:chaohu','ruxu','巢湖・濡須水','xiang'),
                                             ('yangtze:lujiang:danyang','yangtze','長江','yangtze')]]
    row = {'from':'hefei','to':'danyang','id':RUXU,'mode':'river','terrain':'river',
           'maritime':True,'river_segments':reaches}
    # The old strategy board needs its own coordinate system for disaster IDs.
    row['draw'] = board_parts(data,'hefei','danyang',True)
    survey_march.price(row, access, water, data['travel_rules'])
    data['river_routes'].append(row)
    data['travel_routes'].append(row)
    data['transit_control'][RUXU] = ['hefei','danyang']


def board_parts(data,a,b,channel=False):
    origin,end = (data['_road_pins'][k] for k in (a,b))
    if not channel:
        return [dict(mode='land',points=[origin,end])]
    def point(t):
        return [round(x+(y-x)*t,3) for x,y in zip(origin,end)]
    return [dict(mode='land',points=[origin,point(.18)]),
            dict(mode='river',points=[point(.18),point(.82)],river_id='ruxu',reach_id='ruxu:chaohu'),
            dict(mode='land',points=[point(.82),end])]


def apply(base):
    result = copy(base)
    for key,desc in vars(type(base)).items():
        if isinstance(desc,cached_property):
            result.__dict__.pop(key,None)
    result.sha256 = identity(base.sha256)
    data = result.data = dict(base.data, historic_roads=True)
    for key in ('regional_roads','travel_routes','links','river_routes'):
        data[key] = list(data[key])
    data['travel_rules'] = dict(data['travel_rules'], geometry_sha256=result.sha256)
    control = data['transit_control'] = dict(data['transit_control'])
    control['baxi:hanzhong:land'] = ['baxi','hanzhong']
    # The old Chengdu–Yuexi shortcut already ran through Qianwei. Split at
    # the real staging city so neither a hostile seat nor a cut can be skipped.
    for field in ('regional_roads','travel_routes'):
        data[field] = [r for r in data[field] if {r['from'],r['to']}!={'shujun','yuexi'} or r['mode']!='land']
    data['links'] = [e for e in data['links'] if set(e)!={'shujun','yuexi'}]
    control.pop('shujun:yuexi:land',None)
    active = set(data['active_cities'])
    data['_road_pins'] = {c['id']: c['position'] for c in data['cities']}
    # Keep the established route IDs and special passage rules. Replace
    # only the measurements of the two re-surveyed legs on a private copy.
    for i,r in enumerate(data['travel_routes']):
        if r['id'] in REALIGNED:
            row = data['travel_routes'][i] = dict(r)
            survey_march.price(row,[ROADS[r['id']][0]],[],data['travel_rules'])
    for key in NEW:
        metric,_ = ROADS[key]
        a,b,name = key.split(':')
        if not {a,b}<=active:
            continue
        row = {'id':key,'from':a,'to':b,'mode':'land',
               'terrain':'desert' if name in DESERT else 'mountain'}
        if key==TANGLUO:
            row['special']='tangluo'  # distinguish from the parallel Ziwu hazard
        if key==MAONIU:
            row['availability']={'from':list(REOPEN)}
        data['regional_roads'].append(dict(row,draw=board_parts(data,a,b)))
        survey_march.price(row,[metric],[],data['travel_rules'])
        data['travel_routes'].append(row)
        if frozenset((a,b)) not in base.links:
            data['links'].append([a,b])
        control[key]=[a,b,*VIA.get(name,())]
    river(data)
    del data['_road_pins']
    from .road_stations import catalog, stations
    data['road_book'] = catalog(data)
    data['regional_roads'][-1]['road_book'] = data['road_book']
    data['stations'] = stations(data)
    result.index_geography()
    return result


def register(geometry):
    """One stable disaster slot per independent branch, including parallel legs."""
    pins = {}
    for r in geometry.values():
        if r['mode']=='land':
            pins.setdefault(r['from'],r['parts'][0]['start'])
            pins.setdefault(r['to'],r['parts'][-1]['end'])
    from . import world_campaign as world
    for key in (*NEW,RUXU):
        a,b,_=key.split(':',2)
        for k in (a,b):
            if k not in pins:
                pins[k]=world.position(world.SITES[k][3:5])
        parts=[]
        for p in board_parts({'_road_pins':pins},a,b,key==RUXU):
            start,end=p['points']
            # A bend gives parallel highways separate immutable disaster slots.
            mid=[(start[0]+end[0])/2,(start[1]+end[1])/2+1]
            path='M'+'L'.join(f'{x} {y}' for x,y in [start,mid,end])
            parts.append(dict(mode=p['mode'],start=start,end=end,d=path,pieces=[dict(d=path)]))
        geometry[key]={'from':a,'to':b,'mode':'river' if key==RUXU else 'land','parts':parts}

# Only parallel alternatives need an explicit mode. All others participate
# in the standard land/river planner and its multi-city safe-route searches.
CHOICES = {'tangluo':TANGLUO, 'puyin':'fanyang:dai:puyin', 'baixing':'henei:shangdang:baixing', 'taihang':'henei:shangdang:land'}


def capacity(leg,default):
    """Pass traffic bottlenecks before engineering. Independent of direction."""
    if leg['id']=='yinping:shujun:land':
        return 15
    return CAPACITY.get(leg['id'],default)


def _ratio(samples):
    metres = sum(r[2] for r in samples)
    # Give the narrowest walkways the greatest weight. Do not penalise
    # ordinary slopes twice (slope is already included in elapsed days).
    narrow = sum(n for kind,grade,n,_,_ in samples if kind=='gorge')
    return 80-round(45*narrow/metres)


CAPACITY = {key:_ratio(samples) for key,(_,samples) in ROADS.items()}
