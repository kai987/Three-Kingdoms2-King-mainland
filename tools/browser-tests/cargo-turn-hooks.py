"""Worker-only elapsed time. Time the innermost active stage once."""
from collections import Counter
from contextlib import contextmanager
import gc
import json
import pickle
from time import perf_counter

from remake import (army_relief, browser_runtime, campaign, faction_economy, logistics,
                    logistics_rules, session, strategic_ai, transport_candidates, transport_coordination, travel,
                    view_transport, winter_travel)

_elapsed, _calls, _stack = Counter(), Counter(), []
_searches = []
_collections = []

@contextmanager
def _span(name):
    _stack.append(0.)
    start = perf_counter()
    try:
        yield
    finally:
        duration = perf_counter() - start
        _elapsed[name] += duration - _stack.pop()
        _calls[name] += 1
        if _stack:
            _stack[-1] += duration

def _wrap(module, attr, name, *, during_search=False):
    original = getattr(module, attr)
    def measured(*args, **kwargs):
        if during_search and not _stack:
            return original(*args, **kwargs)
        with _span(name):
            return original(*args, **kwargs)
    setattr(module, attr, measured)

def _gc_event(phase, info):
    global _gc_start
    if phase == 'start':
        _gc_start = perf_counter()
    else:
        _collections.append([info['generation'],info['collected'],1000*(perf_counter()-_gc_start)])

gc.callbacks.append(_gc_event)
if _cargo_detail:
    # Search callbacks keep identical input/output and observe the real trial sequence.
    _minimum = logistics_rules.minimum_shipment
    def _sizing(need, room, delivered):
        trials = 0
        def attempt(amount):
            nonlocal trials
            trials += 1
            with _span('trial callback and hazard deductions'):
                return delivered(amount)
        with _span('minimum search'):
            result = _minimum(need,room,attempt)
        _searches.append(trials)
        return result
    logistics_rules.minimum_shipment = _sizing
    for module,attr,label in (
        (logistics,'gross_shipment','ordinary search setup'),
        (army_relief,'shipment','relief search setup'),
    ):
        _wrap(module,attr,label)
    for module, attr, label in (
        (logistics,'projected_grain','projected grain dispatch'),
        (winter_travel,'estimate_cargo','published weight selection'),
        (logistics_rules,'estimate_cargo','legacy weight selection'),
        (winter_travel,'_planning_forecasts','route and snapshot lookup'),
        (winter_travel,'_apply_cargo','weather arithmetic and result-cache lookup'),
        (logistics_rules,'_project_cargo','legacy arithmetic and result-cache lookup'),
    ):
        _wrap(module,attr,label,during_search=True)
    for module, attr in ((logistics,'_cargo_projection'),(winter_travel,'_cargo_inputs'),
                         (logistics_rules,'_cargo_weights')):
        if hasattr(module, attr):
            _wrap(module,attr,'prepare exact cargo inputs',during_search=True)
else:
    for module, attr, label in (
        (browser_runtime.BrowserRuntime,'dispatch_compact_json','worker dispatch'),
        (browser_runtime,'_encode','response encoding'),
        (view_transport.ViewTransport,'pack','compact view packing'),
        (session.CampaignSession,'_decorate_view','view construction'),
        (campaign.Campaign,'view','view construction'),
        (campaign.Campaign,'command','other command and simulation'),
        (campaign.Campaign,'_complete_turn','settlement and calendar'),
        (travel.TravelCampaign,'_arrivals','arrivals'),
        (campaign.Campaign,'validate','required validation'),
        (strategic_ai,'run','remaining strategic AI'),
        (transport_coordination,'_run_recovery','transport outside candidate pages'),
        (transport_candidates.Pass,'build','candidate page evaluation'),
        (faction_economy,'plan','economic planning'),
        (pickle,'dumps','transaction snapshot'),
        (pickle,'loads','transaction snapshot'),
    ):
        _wrap(module,attr,label)

def _read():
    return dict(functions={}, owners_ms={}, elapsed_ms={k:v*1000 for k,v in _elapsed.items()},
                calls=dict(_calls), trials=_searches, gc_overlap=_collections)
