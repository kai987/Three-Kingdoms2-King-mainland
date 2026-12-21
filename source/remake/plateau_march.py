"""March 2.0. Terrain observations are static, exposure rates are game tuning.

The ten medians follow the authored road, not either direction of a march.
Use only the actual, directed travel work for checkpoint settlement. No RNG.
"""
from functools import lru_cache
from math import ceil

# Rebuild with docs/verification/march-20/survey.py.
HEIGHTS = {
    'xiping:huangzhong:land': (2260,2315,2330,2409,2461,2446,2569,2793,2913,2703),
    'huangzhong:liangshao:land': (3154,3269,3400,3227,2860,2912,2956,2848,3044,3269),
    'liangshao:shanshan:land': (4236,3798,2772,2796,2822,2764,2934,2934,3098,2827),
    'yutian:zhangzhung:land': (2361,3675,5056,4942,5373,5694,4899,4951,4399,4885),
    'zhangzhung:taxila:land': (4541,5437,4737,4050,3633,3864,3846,2593,3687,860),
}
THRESHOLDS = (2500,3500,4500,5000)
SPEED = (100,85,65,45,30)
CAPACITY = (80,75,65,55,45)
SICK = (0,4,9,16,25)
LOSS_BPS = (0,15,70,200,400)
HOME = {'huangzhong':1,'liangshao':1,'zhangzhung':3}


def grade(height):
    return sum(height>=base for base in THRESHOLDS)


def configure(road, speed):
    heights = HEIGHTS.get(road['id'])
    if not heights:
        return
    levels = [grade(h) for h in heights]
    cost = sum(100/SPEED[level] for level in levels)/len(levels)
    normal = road['days']
    road['days'] = ceil(road['land_km']*cost/speed)+road['bridge_days']
    road['plateau'] = dict(peak=max(heights), normal=normal, capacity=CAPACITY[max(levels)],
                           estimates={origin:estimate(road['id'],origin,road['days'])
                                      for origin in (road['from'],road['to'])})


@lru_cache(maxsize=128)
def checkpoints(key, origin, days):
    """Return (normal day, exposure in basis points, disabled percent).

    Sample at each normal day's midpoint. A sustained ascent acclimatises
    progressively; descending removes the temporary penalty. A new ascent
    beyond the previous band retains only partial acclimatisation.
    """
    levels = [grade(h) for h in HEIGHTS[key]]
    if key.split(':')[0]!=origin:
        levels.reverse()
    weights = [100/SPEED[level] for level in levels]
    total = sum(weights)
    index, edge = 0, weights[0]
    adapted = HOME.get(origin,0)
    prior, age, burden = adapted, 0, 0
    result = []
    for day in range(1,days+1):
        while index<9 and (day-.5)*total>edge*days:
            index+=1
            edge+=weights[index]
        level = levels[index]
        if level>prior:
            age//=2
        if not level:
            age=0
        factor = max(25,100-age*5) if level>adapted else 25
        if level>prior+1:
            factor+=25
        burden+=LOSS_BPS[level]*factor
        sick = (SICK[level]*factor+50)//100
        if day%10==0 or day==days:
            # Sum the daily fractions before rounding a short last interval.
            result.append((day,(burden+500)//1000,sick))
            burden=0
        prior=level
        age+=bool(level)
    return tuple(result)


def schedule(quote):
    # Only the directed itinerary and its travel times affect checkpoints.
    # Never cache food, snow, current strength or elapsed time.
    return _schedule(tuple((leg['id'] if leg.get('plateau') else None,
                            leg.get('from'),leg['days']) for leg in quote['routes']))


@lru_cache(maxsize=256)
def _schedule(legs):
    start=0
    plan={}
    for key,origin,days in legs:
        if key:
            for day,bps,sick in checkpoints(key,origin,days):
                plan[start+day]=bps,sick
        start+=days
    return plan


def estimate(key, origin, days):
    strength=10000
    for _,bps,sick in checkpoints(key,origin,days):
        strength-=(strength*bps+5000)//10000
    return dict(loss_bps=10000-strength, sick=sick)


def forecast(leg, troops, *, arrival=True):
    for _,bps,sick in checkpoints(leg['id'],leg['from'],leg['days']):
        troops-=(troops*bps+5000)//10000
    return troops*(100-sick)//100 if arrival else troops


def exposure(bps, meal, scale):
    # A shortage and weather-slowed progress at the crossing compound.
    cold = len(meal)>4 and 0<meal[2]<scale and meal[4]>150000
    return bps*(100+25*cold+50*bool(meal[3]))//100


def survivors(before, rate):
    # Round the whole column once. Preserve stable ordering over JSON reloads.
    from .route_hazards import allocate_survivors
    keys=sorted(before)
    total=sum(before.values())
    if not total:
        return dict(before)
    lost=(total*rate+5000)//10000
    return dict(zip(keys,allocate_survivors([before[k] for k in keys],total-lost,total)))


def settle(game, state, unit, journey, ids, tick, bps, sick, convoy):
    from . import war_recovery
    book=journey['supply']
    before={str(i):state.officers[i].troops for i in ids}
    after=survivors(before,bps)
    lost=sum(before.values())-sum(after.values())
    book.setdefault('altitude',[]).append(dict(tick=tick,before=before,after=after,lost=lost,
        after_risks=sum(bool(r['applied']) for r in journey.get('risks',()))))
    for i in ids:
        state.officers[i].troops=after[str(i)]
    if lost:
        state.soldiers['lost']+=lost
        war_recovery.record(state,unit['owner'],journey['source'],'convoy' if convoy else 'march',lost)
    travel=state.extension['travel']
    for key in before:
        if sick:
            travel.setdefault('altitude',{})[key]=[tick,sick]
        elif 'altitude' in travel:
            travel['altitude'].pop(key,None)
    if state.player in (unit['owner'],'observer') and (lost or sick):
        game._note(state,f'高原行軍 #{unit["id"]} · 折損 {lost} 人，暫時不適 {sick}%，休整後恢復。')


def impairment(state, ident):
    hit=state.extension.get('travel',{}).get('altitude',{}).get(str(ident))
    if not hit:
        return 0
    elapsed=max(0,(state.turn-1)*10-hit[0])+max(0,(state.battle or {}).get('round',1)-1)
    return (hit[1]*max(0,10-elapsed)+9)//10


def recover(state):
    travel=state.extension.get('travel',{})
    if 'altitude' in travel:
        active={k:v for k,v in travel['altitude'].items() if v[0]>(state.turn-2)*10}
        if active:
            travel['altitude']=active
        else:
            del travel['altitude']


def validate_status(state):
    active=state.extension['travel']['altitude']
    if not isinstance(active,dict) or not active or not active.keys()<={str(i) for i in state.officers}:
        raise ValueError('Highland roster')
    for entry in active.values():
        if (type(entry) is not list or len(entry)!=2 or any(type(n) is not int for n in entry)
                or not max(0,(state.turn-2)*10)<entry[0]<=(state.turn-1)*10 or not 1<=entry[1]<=32):
            raise ValueError('Highland recovery')


def validate(book,quote,positions,scale):
    entries=book.get('altitude',[])
    if type(entries) is not list or ('altitude' in book and not entries):
        raise ValueError('Altitude ledger')
    expected=schedule(quote)
    manifests=book['ration_manifests']
    index=packet=0
    for tick,work in positions.items():
        day=work//scale
        if tick==book['start_tick'] or day not in expected or positions[tick-1]//scale==day:
            continue
        period,offset=divmod(tick-book['start_tick']-1,10)
        rate=exposure(expected[day][0],book['periods'][period]['days'][offset],scale)
        while packet+1<len(manifests) and manifests[packet+1]['tick']<=tick:
            packet+=1
        hit=entries[index] if index<len(entries) else None
        if (type(hit) is not dict or set(hit)!={'tick','before','after','lost','after_risks'}
                or type(hit['tick']) is not int or hit['tick']!=tick
                or type(hit['after_risks']) is not int or hit['after_risks']!=0
                or type(hit['before']) is not dict or type(hit['after']) is not dict
                or any(type(n) is not int or n<0 for n in (*hit['before'].values(),*hit['after'].values()))
                or hit['before'].keys()!=manifests[packet]['troops'].keys()
                or hit['after']!=survivors(hit['before'],rate)
                or type(hit['lost']) is not int or hit['lost']!=sum(hit['before'].values())-sum(hit['after'].values())):
            raise ValueError('Altitude checkpoint')
        index+=1
    if index!=len(entries):
        raise ValueError('Duplicate altitude checkpoint')
