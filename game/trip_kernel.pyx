# cython: language_level=3, infer_types=False, annotation_typing=False, binding=True, cdivision=False
"""Full seasonal trips in a single interpreter. All game quantities remain Python integers."""
from collections import OrderedDict
from weakref import ref
from remake import logistics_rules as rules, winter_forecast as forecast
from remake import winter_travel as travel, winter_weather as weather, winter_transport
from remake.winter_forecast import (DAY, SHARES, MAX_DAYS, VISIBLE_DAYS, Projection,
                                   _normal_rows, _normal_rates, _conditional_rates)

# Derived from the accepted projection and final fact construction at build time.
include "trip_physics.pxi"

_catalog = None
_layouts = OrderedDict()
MAX_LAYOUTS = 1024


def supports(game, state, out, back, key):
    window = travel._quote_window.get()
    return (window is not None and window[0] is game and window[1] is state
            and bool(out.get('routes')) and bool(back.get('routes'))
            and type(key[2]) is int and key[2]>=0 and type(key[3]) is int and key[3]>0)


def _layout(game, quote, signature):
    global _catalog
    if _catalog is None or _catalog() is not game.catalog:
        _layouts.clear()
        _catalog = ref(game.catalog)
    entry = _layouts.get(signature)
    if entry is None:
        legs = forecast._legs(game, quote, 0, None)
        parts = {part for sections, _ in legs for part, _ in sections}
        entry = (legs, tuple(sorted({part.region for part in parts})),
                 tuple(sorted({part.reach for part in parts if part.reach is not None})))
        _layouts[signature] = entry
        if len(_layouts)>MAX_LAYOUTS:
            _layouts.popitem(last=False)
    else:
        _layouts.move_to_end(signature)
    return entry


class DatedRoutes:
    def __init__(self, snapshot, state):
        self.snapshot = snapshot
        self.options = tuple(sorted(state.extension[weather.POOL]['options'].items()))
        self.ordinal = weather.ordinal((state.year,state.month,state.day))%360
        self.routes = {}

    def prepare(self, game, state, quote, signature):
        if signature in self.routes:
            return self.routes[signature]
        legs, regions, reaches = _layout(game,quote,signature)
        pool = state.extension[weather.POOL]
        marks = tuple((key,cell['depth'],cell['severity'],cell['cold'])
                      for key in regions for cell in (pool['regions'][key],))
        ice = []
        for key in reaches:
            if key in pool['ice']:
                reach=game.catalog.climate.reaches[key]
                cell=pool['ice'][key]
                region=reach['freeze_region_id']
                ice.append((key,region,cell['index'],cell['state'],reach['freeze_sensitivity'],
                            pool['regions'][region]['cold']))
        entry=legs,marks,tuple(ice)
        self.routes[signature]=entry
        return entry


def _direction(game,state,quote,start,conservative,signature,dated):
    quotes=travel._planning_forecasts(game,state,quote)
    key=0,None,start,conservative
    if quotes is not None and key in quotes:
        return quotes[key].copy()
    legs,marks,ice=dated.prepare(game,state,quote,signature)
    result=forecast._route(legs,dated.ordinal,start,dated.options,marks,ice,conservative)
    base,base_food=forecast._base(legs)
    blocked=travel.closed_at_node(state,quote,0)
    if blocked is None and legs:
        blocked=travel.medium(state,legs[0][0][0][0])[3]
    facts=physical_facts(result,base,base_food,blocked)
    if quotes is None:
        return facts
    quotes[key]=facts
    return facts.copy()


def evaluate(game,state,out,back,key):
    outward,returning,units,denominator,strict=key
    # candidate_quotes validates weather, ice, date and options at the order boundary.
    snapshot=travel._quote_window.get()[3]
    phase=game._ai_routes[1]
    dated=phase.get('connected_trip_geometry')
    if dated is None or dated.snapshot is not snapshot:
        dated=phase['connected_trip_geometry']=DatedRoutes(snapshot,state)
    token=forecast._trip_projection.set(project)
    try:
        a=_direction(game,state,out,0,False,outward,dated)
        days=a['expected_arrival_days']
        b=_direction(game,state,back,days,False,returning,dated)
        if a['bounded'] or a['currently_blocked'] or b['bounded'] or b['currently_blocked']:
            return None
        back_days=b['expected_arrival_days']
        delayed=days
        out_weight=a['total_ration_weight']
        return_weight=b['total_ration_weight']
        c=None
        if strict:
            c=_direction(game,state,out,0,True,outward,dated)
            delayed=max(days,c['expected_arrival_days'])
            d=_direction(game,state,back,delayed,True,returning,dated)
            if c['bounded'] or d['bounded']:
                return None
            out_weight=max(out_weight,c['total_ration_weight'])
            return_weight=max(return_weight,d['total_ration_weight'])
            back_days=max(back_days,d['expected_arrival_days'])
        divisor=denominator*rules.RATION_SCALE
        out_meal=rules.ceil_div(units*out_weight,divisor)
        return_meal=rules.ceil_div(units*return_weight,divisor)
        protected=rules.ceil_div((out_meal+return_meal)*winter_transport.SAFETY_PERCENT,100)
        return days,back_days,delayed,protected,a,c
    finally:
        forecast._trip_projection.reset(token)
