"""Test-worker-only wall attribution. Local monitoring also tracks resumed generators."""
import gc
import importlib
import json
import pickle
import sys
from collections import defaultdict
from time import perf_counter

_monitor = sys.monitoring
_tool = _monitor.PROFILER_ID
_monitor.use_tool_id(_tool, "spectator turn attribution")
_codes = {}
_rows = defaultdict(lambda: [0, 0.0, 0.0, 0])
_stack = []
_gc_runs = []
_gc_start = 0.0


def _collection(phase, info):
    global _gc_start
    if phase == 'start':
        _gc_start = perf_counter()
    else:
        _gc_runs.append((info['generation'], info['collected'], (perf_counter() - _gc_start) * 1000))


gc.callbacks.append(_collection)
_totals_by_owner = defaultdict(float)
_abi_json_seconds = defaultdict(float)


_phase_ms = defaultdict(float)
_phase_roots = {
    'campaign.Campaign.view': 'view construction',
    'session.CampaignSession._decorate_view': 'view construction',
    'view_transport.ViewTransport.pack': 'view packing',
    'browser_runtime._encode': 'response encoding',
    'campaign.Campaign.validate': 'validation',
    'restore_routes._prepare': 'validation',
    'campaign.Campaign._complete_turn': 'calendar and settlement',
    'travel.TravelCampaign._arrivals': 'arrivals',
    'march_supply.advance_unit': 'army movement',
    'logistics.process_arrivals': 'convoy movement',
    'pickle.dumps': 'transaction snapshot',
    'pickle.loads': 'transaction snapshot',
}
_ai_roots = {
    'strategic_ai.run': 'other strategic AI',
    'strategic_ai._open_ai_queue': 'AI queue',
    'faction_economy.plan': 'economic planning',
    'transport_coordination._run_recovery': 'transport scheduling',
    'strategic_ai.StrategicAI.reinforce': 'reinforcement',
    'strategic_ai.StrategicAI.leading_attack': 'offensive planning',
    'strategic_ai.StrategicAI.provisioned': 'military provisioning',
    'diplomacy.execute': 'diplomacy',
    'diplomacy.request_available_grain': 'diplomacy',
    'domestic.run_automatic': 'domestic orders',
    'domestic.finish_faction_turn': 'faction settlement',
    'strategic_ai.StrategicAI.personnel_or_recruit': 'personnel',
}


def _begin(code, _offset, *, resume=False):
    name = _codes[code]
    row = _rows[name]
    row[3 if resume else 0] += 1
    strategic = name == 'strategic_ai.run' or bool(_stack and _stack[-1][3])
    inherited = _stack[-1][4] if _stack else 'other Python'
    phase = (_ai_roots if strategic else _phase_roots).get(name, inherited)
    _stack.append([name, perf_counter(), 0.0, strategic, phase])


def _end(code, offset, value):
    name, start, children, strategic, phase = _stack.pop()
    assert _codes[code] == name
    elapsed = perf_counter() - start
    _rows[name][1] += elapsed
    _rows[name][2] += elapsed - children
    if _stack:
        _stack[-1][2] += elapsed
        if _stack[-1][0] == 'ai_core._web_request' and name in ('json.dumps', 'json.loads'):
            _abi_json_seconds[name] += elapsed
    owner = 'strategic' if strategic else 'non_strategic'
    _totals_by_owner[owner] += elapsed - children
    _phase_ms[phase] += (elapsed - children)*1000


def _watch(name, function):
    _codes[function.__code__] = name
    _monitor.set_local_events(_tool, function.__code__, _events)


_events = 0
for _event, _callback in [(sys.monitoring.events.PY_START, _begin),
                          (sys.monitoring.events.PY_RESUME, lambda code, offset: _begin(code, offset, resume=True)),
                          (sys.monitoring.events.PY_RETURN, _end),
                          (sys.monitoring.events.PY_YIELD, _end),
                          (sys.monitoring.events.PY_UNWIND, _end)]:
    if _event == sys.monitoring.events.PY_UNWIND:
        _monitor.set_events(_tool, _event)
        _callback = lambda code, offset, exc: _end(code, offset, exc) if code in _codes else None
    else:
        _events |= _event
    _monitor.register_callback(_tool, _event, _callback)

for _module, _methods in {
    'browser_runtime': 'BrowserRuntime.dispatch_compact_json BrowserRuntime.dispatch_json _encode',
    'session': 'CampaignSession.command CampaignSession._decorate_view CampaignSession._scenario_previews',
    'campaign': 'Campaign.to_dict Campaign.command Campaign._observe_turn Campaign.validate Campaign.view Campaign._complete_turn',
    'campaign_expansion': 'ExpandedCampaign._expanded_catalog_view',
    'view_transport': 'ViewTransport.pack',
    'strategic_ai': 'run _open_ai_queue StrategicAI.plan StrategicAI.reinforce StrategicAI.leading_attack StrategicAI.provisioned StrategicAI.quote StrategicAI.support_frontline StrategicAI.personnel_or_recruit',
    'facilities': 'view _resident',
    'civil_staff': 'view _immutable_record',
    'equipment': 'view',
    'treasures': 'view',
    'historical_campaigns': 'process',
    'city_development': 'view',
    'granary_demand': 'inbound for_city',
    'transport_offer_cache': 'CityOfferCache.refresh',
    'transport_coordination': '_run_recovery _discover _try_recovery _commit',
    'transport_candidates': 'Pass.build Pass._city_offer_page Pass._city_routes Pass._ordinary Pass._market Pass._granary_quote Pass._market_route Pass.trip Pass._relief Pass._transshipment',
    'transport_allocation': '_order select',
    'granary_planning': 'Network.collect Network._donor Network._eligible Network.shipment',
    'regional_procurement': 'Planner.options Planner._source_offer _meal',
    'grain_dispatch': '_donors _options',
    'faction_economy': 'plan _monthly_schedule _forecast_batch pending',
    'military_budget': 'budgets _staffed_budget fixed_expenses',
    'city_economy': 'monthly_income',
    'domestic': 'view run_automatic finish_faction_turn recruitment_preview training_preview allocation_preview',
    'diplomacy': 'execute request_available_grain',
    'logistics': 'view _validate_cargo process_arrivals _safe_options projected_grain _eligible escort_defence',
    'logistics_rules': 'minimum_shipment _apply_weights',
    'travel': 'TravelCampaign._arrivals TravelCampaign._python_supply_paths TravelCampaign._travel_path',
    'winter_forecast': 'estimate _project',
    'march_supply': 'advance_unit',
    'army_relief': 'Planner.candidates shipment',
    'army_ration_budget': 'plan',
    'ai_core': '_web_request',
    'restore_routes': '_prepare',
}.items():
    _mod = importlib.import_module('remake.' + _module)
    for _method in _methods.split():
        _obj = _mod
        for _attr in _method.split('.'):
            _obj = getattr(_obj, _attr, None)
        if _obj is not None and hasattr(_obj, '__code__'):
            _watch(_module + '.' + _method, _obj)
for _name, _mod in list(sys.modules.items()):
    _f = getattr(_mod, 'validate', None)
    if _name.startswith('remake.') and hasattr(_f, '__code__') and _f.__module__ == _name:
        _watch(_name[7:] + '.validate', _f)

# Builtin buffer operations do not expose Python code objects.
def _wrap(module, name):
    original = getattr(module, name)

    def measured(*args, **kwargs):
        return original(*args, **kwargs)
    # Give each wrapper a separate monitored code object.
    measured.__code__ = measured.__code__.replace(co_name=name, co_firstlineno=1000 + len(_codes))
    _watch(module.__name__ + '.' + name, measured)
    setattr(module, name, measured)


for _module, _names in [(pickle, ('dumps','loads')), (json, ('dumps','loads'))]:
    for _name in _names:
        _wrap(_module, _name)


from remake import ai_core as _ai_core

_original_call = _ai_core._web_call
_abi_counts = []


def _timed_call(raw):
    reply = _original_call(raw)
    _abi_counts.append((len(raw), len(reply)))
    return reply


_watch('ai_core.javascript_round_trip', _timed_call)
_ai_core._web_call = _timed_call


def _read():
    assert not _stack
    result = {'exclusive_phase_ms': dict(_phase_ms), 'abi_python_json_ms': {k: v*1000 for k,v in _abi_json_seconds.items()}, 'gc_overlapping': list(_gc_runs), 'abi_request_response_characters': list(_abi_counts),
              'allocated_blocks_at_read': sys.getallocatedblocks() if hasattr(sys, 'getallocatedblocks') else None,
              'functions': {k: [n, a*1000, b*1000, r] for k, (n,a,b,r) in _rows.items()},
              'owners_ms': {k: v*1000 for k,v in _totals_by_owner.items()}}
    _rows.clear()
    _totals_by_owner.clear()
    return result
