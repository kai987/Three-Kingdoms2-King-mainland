"""Scoped to one browser command. Timers and detailed counters use separate runs."""
from collections import Counter
import hashlib
from functools import wraps
from itertools import count
from textwrap import dedent
from time import perf_counter
import inspect
import json
from remake import transport_candidates as tc, winter_forecast as wf, winter_travel as wt
from remake import winter_transport, winter_weather, logistics_rules, march_supply

def reset_trip_probe():
    global elapsed, calls, in_trip, inner, consumers, groups, sequence, pending
    elapsed=Counter()
    calls=Counter()
    inner=Counter()
    consumers=Counter()
    groups={}
    sequence=count()
    pending=[]
    in_trip=False
    global captured, cursor
    captured=[]
    cursor=0
    if 'resident' in globals():resident.reset_costs()

def finish_trip_probe():
    if probe_mode=='capture':return captured
    if probe_mode in ('abi','registered','crossing'):
        assert cursor==len(oracle)
        elapsed['cleanup']=resident.maintenance['cleanup_ms']/1000
        calls.update({k:v for k,v in resident.maintenance.items() if k!='cleanup_ms'})
    return dict(elapsed_ms={k:v*1000 for k,v in elapsed.items()}, calls=dict(calls),
                inner=dict(inner), consumers=dict(consumers), groups=list(groups.values()))

def begin(owner, out, back, ids, key):
    global in_trip
    in_trip=True
    if probe_mode=='capture':
        global stage_rows, current_key
        stage_rows=[]
        current_key=key
    if probe_mode=='counts':
        frame=inspect.currentframe().f_back.f_back
        name=frame.f_code.co_name
        while frame and frame.f_code.co_name not in ('_city_routes','_relief'):
            frame=frame.f_back
        channel='other'
        if frame:
            if frame.f_code.co_name=='_relief': channel='relief'
            elif name=='_ordinary':channel='ordinary'
            elif name=='safety' or frame.f_locals.get('_ct_stage')=='regional':channel='regional'
            else:channel='granary' if '_ct_granary' in frame.f_locals and frame.f_locals.get('_ct_stage')=='granary' else 'regional'
        # Only ordinary and the granary pre-requote shortlist expose the whole
        # group before evaluating its first member. Conditional second quotes are singles.
        grouped=frame and (channel=='ordinary' or (channel=='granary' and name=='_city_routes'
                    and frame.f_locals.get('trip') is None and owner.features.get('requote')))
        group=frame.f_locals['_ct_group'] if grouped else next(sequence)
        groups.setdefault(group,dict(channel=channel,misses=0))['misses']+=1
        consumers[channel]+=1
        calls['strict' if key[-1] else 'ordinary']+=1
        calls['fallback_quote_days_retained']+=int(not owner.route_query)
        rc=wf._route.cache_info()
        pending[:]=[rc.misses, inner['project'],inner['uncached']]
    return perf_counter()

def end(start,result):
    global in_trip
    elapsed['seasonal_miss_body']+=perf_counter()-start
    in_trip=False
    if probe_mode=='capture':
        captured.append((current_key,stage_rows,None if result is None else result[3]))
    calls['seasonal_misses']+=1
    if probe_mode=='counts':
        calls['with_projection']+=inner['project']>pending[1]
        calls['with_uncached_estimate']+=inner['uncached']>pending[2]
        calls['blocked_or_bounded']+=result is None

def count_use(owner,key,hit):
    frame=inspect.currentframe().f_back.f_back
    origin=frame.f_code.co_name
    while frame and frame.f_code.co_name not in ('_city_routes','_relief'):
        frame=frame.f_back
    if frame is None:label='other'
    elif frame.f_code.co_name=='_relief':label='relief'
    elif origin=='_ordinary':label='ordinary'
    elif origin=='safety':label='regional_safety'
    elif frame.f_locals.get('_ct_stage')=='regional':label='regional_final'
    elif owner.features.get('requote'):label='granary_initial'
    else:label='granary_final'
    inner[label+('_outer_hit' if hit else '_outer_miss')]+=1


def change(text,old,new):
    assert text.count(old)==1, old
    return text.replace(old,new)

def method(name,transform):
    code=dedent(inspect.getsource(getattr(tc.Pass,name)))
    local={}
    exec(compile(transform(code),'<connected-trip-diag>','exec'),tc.__dict__,local)
    setattr(tc.Pass,name,local[name])

def trip_code(s):
    s=change(s,"        facts = winter_forecast.estimate", "        _ct_start = _ct_begin(self,quote,back,ids,key)\n        facts = winter_forecast.estimate")
    # Both bounded exits use the same cache assignment, at different indentation levels.
    lines=[]
    for line in s.splitlines():
        if line.strip()=='self.trips[key] = None':
            lines.append(line.replace('self.trips[key] = None','_ct_end(_ct_start,None)'))
        if line.strip()=='self.trips[key] = result':
            lines.append('    if seasonal: _ct_end(_ct_start,result)')
        lines.append(line)
    if probe_mode=='counts':
        lines.insert(lines.index('    if key in self.trips:'), '    _ct_use(self,key,key in self.trips)')
        lines.insert(lines.index('    if key in self.trips:')+1,"        _ct_calls()['outer_hits']+=1")
    if probe_mode in ('abi','registered','crossing'):
        # Replace only the seasonal miss body. All original hits and nonseasonal paths stay live.
        start=lines.index('    if seasonal:')
        stop=lines.index('    else:',start)
        end=lines.index('    self.trips[key] = result',stop)
        lines=lines[:start]+['    if seasonal:',
            '        result=_ct_evaluate(game,state,quote,back,key)',
            '        if result is None:',
            '            self.trips[key]=None',
            '            return None']+lines[stop:end-1]+lines[end:]
        construct=lines.index('    result = days, return_days, conservative_days, protected, facts, conservative')
        lines[construct]='    '+lines[construct]
    return '\n'.join(lines)

def city_code(s):
    for marker,label in [('        for raw in self._route_shortlist(routes):','ordinary'),
                         ('            for row in self._route_shortlist(rows) if self.features else rows[:SHORTLIST]:','granary')]:
        spaces=marker[:len(marker)-len(marker.lstrip())]
        s=change(s,marker,spaces+f"_ct_stage='{label}'; _ct_group=_ct_next()"+ ('; _ct_granary=True' if label=='granary' else '')+'\n'+marker)
    marker="        if regional is not None and 'regional' in demand.channels and demand.remaining:"
    return change(s,marker,"        _ct_stage='regional'\n"+marker)

def wrap(obj,name,label):
    original=getattr(obj,name)
    @wraps(original)
    def measured(*a,**kw):
        if in_trip:
            inner[label]+=1
            if label=='estimate':
                inner['conservative_estimates' if kw.get('conservative',False) else 'expected_estimates']+=1
                if kw.get('start_in',0):inner['dated_returns']+=1
        return original(*a,**kw)
    setattr(obj,name,measured)

reset_trip_probe()
tc._ct_begin,tc._ct_end=begin,end
tc._ct_use=count_use
tc._ct_calls=lambda:calls
tc._ct_next=lambda:next(sequence)
method('trip',trip_code)
if probe_mode=='counts':
    method('_city_routes',city_code)
    for obj,name,label in ((wf,'estimate','estimate'),(wf,'_estimate_uncached','uncached'),
                            (wf,'_legs','legs'),(wf,'_project','project'),(winter_transport,'seasonal_meals','meals')):
        wrap(obj,name,label)

if probe_mode=='counts':
    planning=wt._planning_forecasts
    def counted_bucket(game,state,quote):
        window=wt._quote_window.get()
        if not in_trip or window is None:
            bucket=planning(game,state,quote)
            if in_trip:inner['unscoped']+=1
            return bucket
        objects,shapes=window[2:4]
        had=id(quote) in objects
        n=len(shapes)
        bucket=planning(game,state,quote)
        inner['object_hits' if had else 'equivalent_shapes' if len(shapes)==n else 'new_shapes']+=1
        return bucket
    wt._planning_forecasts=counted_bucket
    def cache_in_scope(fn,label):
        @wraps(fn)
        def call(*a,**kw):
            if not in_trip:return fn(*a,**kw)
            before=fn.cache_info().misses
            result=fn(*a,**kw)
            inner[label+('_hit' if fn.cache_info().misses==before else '_miss')]+=1
            return result
        call.cache_info=fn.cache_info
        return call
    for name in ('_route','_base'):
        setattr(wf,name,cache_in_scope(getattr(wf,name),name))
if probe_mode=='capture':
    reference_estimate=wf.estimate
    reference_route=wf._route
    raw_projection=None
    def capture_route(*a,**kw):
        global raw_projection
        value=reference_route(*a,**kw)
        if in_trip:raw_projection=value
        return value
    def capture_estimate(*a,**kw):
        global raw_projection
        if not in_trip:return reference_estimate(*a,**kw)
        raw_projection=None
        value=reference_estimate(*a,**kw)
        stage_rows.append(([kw.get('start_in',0),kw.get('conservative',False)],tuple(value.values()),raw_projection))
        return value
    wf._route=capture_route
    wf.estimate=capture_estimate
if probe_mode in ('abi','registered','crossing'):
    import trip_probe as resident
    wf._project=resident.oracle_project
    def deep_tuple(item):
        return tuple(map(deep_tuple,item)) if isinstance(item,list) else item
    oracle=[]
    originals=[]
    for key,stages,protected in json.loads(oracle_json):
        records=[]
        for date,values,projection in stages:
            records.append((tuple(date),deep_tuple(values),None if projection is None else wf.Projection(*deep_tuple(projection))))
        originals.append([resident.materialize(rec[1]) for rec in records] if probe_mode=='crossing' else None)
        oracle.append((deep_tuple(key),records+[None]*(4-len(records))+[protected]))
    def evaluate(game,state,quote,back,key):
        global cursor
        expected,records=oracle[cursor]
        cursor+=1
        assert key==expected
        start=perf_counter()
        result=resident.evaluate(game,state,quote,back,key[2],key[3],key[4],records,key,probe_mode!='abi')
        elapsed['resident_lifecycle']+=perf_counter()-start
        calls['native_calls']+=1
        if probe_mode=='crossing':
            start=perf_counter()
            for _ in range(8):
                resident.exchange(game,state,quote,back,key,result)
            elapsed['eight_ref_exchanges']+=perf_counter()-start
            start=perf_counter()
            for _ in range(4):
                copy=resident.reconstruct(records,originals[cursor-1],key[4])
                del copy
            elapsed['four_reconstructions']+=perf_counter()-start
        return result
    tc._ct_evaluate=evaluate
