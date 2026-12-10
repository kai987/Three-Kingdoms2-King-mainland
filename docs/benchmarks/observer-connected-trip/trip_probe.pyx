# cython: language_level=3, infer_types=False, annotation_typing=False, binding=True, cdivision=False
"""Synthetic resident ABI. No native travel arithmetic or dispatch."""
from remake import winter_forecast as f, winter_travel as t, winter_weather as w
from remake import logistics_rules as rules, winter_transport
from time import perf_counter
from collections import OrderedDict
from weakref import ref

# Python scalars are borrowed objects. Preserve arbitrary integer precision.
FIELDS=('base_days','expected_arrival_days','visible_weather_extra_days','seasonal_extra_days',
        'predicted_ice_wait_days','currently_blocked','seasonal_freeze_risk','base_ration_weight',
        'total_ration_weight','visible_weather_extra_weight','seasonal_extra_weight','waiting_ration_weight',
        'cargo_loss_weight','extra_days','extra_weight','reaches','bounded')

projection_oracle=None
original_project=f._project
def oracle_project(*args, **kw):
    if projection_oracle is not None:
        return projection_oracle
    return original_project(*args, **kw)


maintenance={}
catalog_owner=None
layouts=OrderedDict()
layout_limit=1024
def reset_costs():
    maintenance.update(registrations=0,snapshots=0,released=0,cleanup_ms=0.,uncached_snapshots=0,layout_added=0,layout_evicted=0)
reset_costs()

class Phase:
    def __init__(self, token, state):
        self.token=token
        pool=state.extension[w.POOL]
        self.calendar=w.ordinal((state.year,state.month,state.day))%360,tuple(sorted(pool['options'].items()))
        self.routes={}
        maintenance['snapshots']+=1
    def __del__(self):
        now=perf_counter()
        self.routes.clear()
        self.token=None
        maintenance['released']+=1
        maintenance['cleanup_ms']+=(perf_counter()-now)*1000

def context(game,state):
    window=t._quote_window.get()
    if window is None or window[0] is not game or window[1] is not state:
        maintenance['uncached_snapshots']+=1
        return None
    phase=game._ai_routes[1]
    ctx=phase.get('connected_trip_probe')
    if ctx is None or ctx.token is not window[3]:
        ctx=phase['connected_trip_probe']=Phase(window[3],state)
    return ctx

def geometry(game,state,quote,signature,ctx):
    if ctx is not None and signature in ctx.routes:
        return ctx.routes[signature]
    pool=state.extension[w.POOL]
    global catalog_owner
    if catalog_owner is None or catalog_owner() is not game.catalog:
        layouts.clear()
        catalog_owner=ref(game.catalog)
    entry=layouts.get(signature)
    if entry is None:
        legs=f._legs(game,quote,0,None)
        parts={part for sections,_ in legs for part,_ in sections}
        entry=(legs, tuple(sorted({part.region for part in parts})),
               tuple(sorted({part.reach for part in parts if part.reach is not None})))
        layouts[signature]=entry
        maintenance['layout_added']+=1
        if len(layouts)>layout_limit:
            layouts.popitem(last=False)
            maintenance['layout_evicted']+=1
    else:
        layouts.move_to_end(signature)
    legs,regions,reaches=entry
    marks=tuple((key,cell['depth'],cell['severity'],cell['cold'])
                for key in regions
                for cell in (pool['regions'][key],))
    ice=[]
    for area in reaches:
        if area not in pool['ice']:
            continue
        reach=game.catalog.climate.reaches[area]
        cell=pool['ice'][area]
        region=reach['freeze_region_id']
        ice.append((area,region,cell['index'],cell['state'],reach['freeze_sensitivity'],pool['regions'][region]['cold']))
    prepared=legs,marks,tuple(ice)
    if ctx is not None:
        ctx.routes[signature]=prepared
        maintenance['registrations']+=1
    return prepared

def direction(game,state,quote,start,strict,stage,signature,ctx):
    global projection_oracle
    bucket=t._planning_forecasts(game,state,quote)
    key=(0,None,start,strict)
    if bucket is not None and key in bucket:
        return bucket[key].copy()
    legs,marks,ice=geometry(game,state,quote,signature,ctx)
    if ctx is not None:
        ordinal,options=ctx.calendar
    else:
        ordinal=w.ordinal((state.year,state.month,state.day))%360
        options=tuple(sorted(state.extension[w.POOL]['options'].items()))
    # Use the genuine shared route/base LRU keys. The diagnostic's cold projection
    # callback returns a captured Projection so neighboring users see the same entry.
    projection_oracle=stage[2]
    try:
        f._route(legs,ordinal,start,options,marks,ice,strict)
    finally:
        projection_oracle=None
    f._base(legs)
    blocked=t.closed_at_node(state,quote,0)
    if blocked is None and legs:
        blocked=t.medium(state,legs[0][0][0][0])[3]
    facts=materialize(stage[1])
    if bucket is None:
        return facts
    bucket[key]=facts
    return facts.copy()

def evaluate(game,state,quote,back,units,denominator,strict,records,key,register=True):
    if type(units) is not int or type(denominator) is not int or denominator<=0:
        raise ValueError('unexpected ration input')
    ctx=context(game,state) if register else None
    a=direction(game,state,quote,0,False,records[0],key[0],ctx)
    b=direction(game,state,back,a['expected_arrival_days'],False,records[1],key[1],ctx)
    if a['bounded'] or a['currently_blocked'] or b['bounded'] or b['currently_blocked']:
        return None
    days=a['expected_arrival_days']
    back_days=b['expected_arrival_days']
    delayed=days
    c=None
    if strict:
        c=direction(game,state,quote,0,True,records[2],key[0],ctx)
        delayed=max(days,c['expected_arrival_days'])
        d=direction(game,state,back,delayed,True,records[3],key[1],ctx)
        if c['bounded'] or d['bounded']:
            return None
        back_days=max(back_days,d['expected_arrival_days'])
    # The hypothetical native kernel supplies these scalar outputs, alongside
    # the forecast values. No extra nested Python objects are decoded on hits.
    return days,back_days,delayed,records[4],a,c


def materialize(record):
    return {'base_days':record[0],'expected_arrival_days':record[1],'visible_weather_extra_days':record[2],'seasonal_extra_days':record[3],'predicted_ice_wait_days':record[4],'currently_blocked':record[5],'seasonal_freeze_risk':record[6],'base_ration_weight':record[7],'total_ration_weight':record[8],'visible_weather_extra_weight':record[9],'seasonal_extra_weight':record[10],'waiting_ration_weight':record[11],'cargo_loss_weight':record[12],'extra_days':record[13],'extra_weight':record[14],'reaches':record[15],'bounded':record[16]}

def exchange(game,state,out,back,key,oracle_result):
    # Calibration only: real arguments and full already-built return object, no allocation.
    # CPython borrows the input references and owns a new reference to the result.
    return oracle_result


def reconstruct(records, originals, strict):
    directions=[]
    for i in range(4 if strict else 2):
        stage=records[i]
        if stage[2] is None:
            raw=originals[i]
        else:
            raw=materialize(stage[1])
        directions.append(raw.copy())
    a,b=directions[:2]
    if a['bounded'] or a['currently_blocked'] or b['bounded'] or b['currently_blocked']:
        return None
    c,d=directions[2:] if strict else (None,None)
    if strict and (c['bounded'] or d['bounded']):
        return None
    outward=a['expected_arrival_days']
    back_days=b['expected_arrival_days']
    return (outward,max(back_days,d['expected_arrival_days']) if strict else back_days,
            max(outward,c['expected_arrival_days']) if strict else outward,records[4],a,c)
