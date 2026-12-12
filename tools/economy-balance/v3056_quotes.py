"""Capture the actual frontline quote stack without calling route or forecast rules."""
from collections import Counter
from contextlib import contextmanager
from inspect import getsourcelines
import sys

from remake import ai_core, logistics, logistics_rules, march_supply, transport_capacity
from remake import winter_forecast, winter_transport, winter_travel, winter_weather
from remake.strategic_ai import StrategicAI
from v3055_capture import freeze

TOOL = 4


def sites(function, markers):
    lines, first = getsourcelines(function)
    found = {}
    for label, fragment in markers.items():
        alternatives = fragment if isinstance(fragment, tuple) else (fragment,)
        matches = [first+index for index, line in enumerate(lines) if line.strip() in alternatives]
        if len(matches) != 1:
            raise ValueError(f'Ambiguous {function.__qualname__}/{label}: {matches}')
        found[matches[0]] = label
    return found


def pick(local, *names):
    return {name: freeze(local[name]) for name in names}


PROBES = [
    ('frontline', StrategicAI.support_frontline, (), {}),
    ('support', logistics.dispatch_ai_supply, ('gold_goal', 'grain_goal', 'require_return', 'seasonal', 'max_turns'), {
        'request': "pool = _pool(state)",
        'donor': 'if source.grain - rations < floor:',
        'candidates': 'if not candidates:',
        'order': 'dispatch(game, state, dict(source=source_id, target=target.id, officers=[escort],'}),
    ('batch', logistics._supply_routes, ('owner', 'pairs', 'policy'), {}),
    ('rust_batch', ai_core.routes, (), {}),
    ('options', logistics._safe_options, ('policy',), {
        'enumerate': 'known=set()',
        'lookup': "if (quote is not None and mode == 'fastest' and not policy['allow_sea']",
        'main_gates': 'if quote is not None and not _dangerous(quote, policy) and safe_capacity_route(game,state,quote):',
        'dedup': 'if key in known:',
        'rank': "choices.append((at_risk, days, quote['distance_km'], mode, quote))"}),
    ('choice', logistics._safe_quote, ('policy',), {}),
    ('direct_path', logistics._safe_path, ('source', 'target', 'owner', 'mode', 'policy', 'load'), {}),
    ('danger', logistics._dangerous, ('quote', 'policy'), {}),
    ('capacity', logistics.safe_capacity_route, ('quote',), {}),
    ('capacity_feature', transport_capacity.enabled, ('feature',), {}),
    ('days', winter_travel.quote_days, ('quote', 'position', 'wait'), {}),
    ('risk', winter_travel.route_risk, ('quote', 'days'), {}),
    ('plain_rations', logistics._rations, ('quote', 'ids', 'cargo'), {}),
    ('initial_segment', march_supply.initial_days, ('quote', 'owner'), {}),
    ('plain_supply', march_supply.quote_supply, ('quote', 'total_troops', 'officer_count', 'reserves', 'days'), {}),
    ('plain_weight', march_supply.quoted_weight, ('quote', 'days', 'offset', 'version'), {}),
    ('gross', logistics.gross_shipment, ('quote', 'needed', 'capacity'), {}),
    ('net', logistics.projected_grain, ('quote', 'grain', 'progress', 'remainder', 'position'), {}),
    ('cargo_forecast', winter_travel.estimate_cargo, ('quote', 'grain', 'position', 'remainder'), {}),
    ('cargo_rates', winter_travel._apply_cargo, ('grain', 'remainder', 'rates'), {}),
    ('escort', logistics.escort_rations, ('ids', 'outward', 'backward', 'reserves'), {}),
    # The historical probe records actual _route inputs and cache outcomes.
    # Older engines calculate these directly inside estimate.
    ('season', getattr(winter_forecast, '_estimate_uncached', winter_forecast.estimate), ('quote', 'position', 'stop', 'start_in', 'conservative'), {
        'cache_inputs': (
            "result=_route(legs,ordinal,start_in,tuple(sorted(pool['options'].items())),marks,tuple(ice_marks),conservative)",
            'result=_route(legs,ordinal,start_in,options,marks,ice_marks,conservative)'),
        'cache_result': 'base, base_food=_base(legs)'}),
    ('seasonal_meals', winter_transport.seasonal_meals, ('ids', 'outward', 'returning', 'reserves'), {}),
    ('dispatch', logistics.dispatch, ('payload', 'owner', 'emergency_grain'), {}),
]


class Quotes:
    """Full and count-only modes share the same scoped call identification."""
    def __init__(self, *, recording):
        self.recording = recording
        self.probes = {function.__code__: (name, fields, sites(function, markers))
                       for name, function, fields, markers in PROBES}
        self.active = {}
        self.batches = {}
        self.counts = Counter()
        self.rows = []
        self.order = 0
        self.ledger_position = None

    @contextmanager
    def installed(self, ledger_position):
        self.ledger_position = ledger_position
        monitor = sys.monitoring
        events = monitor.events
        monitor.use_tool_id(TOOL, 'tk2-v3056-quotes')
        try:
            for event, callback in ((events.PY_START, self.start), (events.PY_RETURN, self.end),
                                    (events.PY_UNWIND, self.unwind), (events.LINE, self.line)):
                monitor.register_callback(TOOL, event, callback)
            monitor.set_events(TOOL, events.PY_UNWIND)
            for code, (_, _, markers) in self.probes.items():
                local = events.PY_START | events.PY_RETURN
                if markers and self.recording:
                    local |= events.LINE
                monitor.set_local_events(TOOL, code, local)
            yield
        finally:
            monitor.set_events(TOOL, 0)
            for code in self.probes:
                monitor.set_local_events(TOOL, code, 0)
            for event in (events.PY_START, events.PY_RETURN, events.PY_UNWIND, events.LINE):
                monitor.register_callback(TOOL, event, None)
            monitor.free_tool_id(TOOL)
            self.active.clear()
            self.batches.clear()
            self.ledger_position = None

    def _append(self, row):
        self.order += 1
        row['order'] = self.order
        self.rows.append(row)

    def start(self, code, offset):
        name, fields, _ = self.probes[code]
        frame = sys._getframe(1)
        local = frame.f_locals
        parent = frame.f_back
        if name == 'frontline':
            # Only a parent call identity is needed here. Do not capture its whole AI pass.
            self.active[id(frame)] = ('frontline', None, None)
            return
        if name == 'support':
            if local['target'].id != 'xindu' or local['target'].owner != 'wei':
                return
            parent_code = parent.f_code
            if parent_code is not StrategicAI.support_frontline.__code__:
                return
        elif not self.active:
            return
        else:
            # One or more uninstrumented wrappers can be between probes.
            while parent is not None and id(parent) not in self.active:
                parent = parent.f_back
            if parent is None or self.active[id(parent)][0] == 'frontline':
                return

        self.counts[name+':start'] += 1
        if not self.recording:
            self.active[id(frame)] = (name, None, None)
            return
        state = local.get('state')
        info = pick(local, *fields)
        if name == 'support':
            target = local['target']
            info.update(target=target.id, owner=target.owner, gold=target.gold, grain=target.grain,
                        caller=parent.f_code.co_qualname)
        if name in ('options', 'choice'):
            source, target = local['source'], local['target']
            quotes = local['quotes']
            info.update(source=source.id, target=target.id, owner=source.owner,
                        owner_matches=state.cities[source.id].owner == source.owner,
                        passed_quotes=quotes is not None, passed_batch=self._batch_id(quotes))
        if name == 'escort':
            info.update(people=[{'id': ident, 'troops': state.officers[ident].troops} for ident in local['ids']],
                        officer_units=march_supply.OFFICER_UNITS)
        if name == 'season':
            info.update(forecast_version=state.extension.get(winter_forecast.FIELD),
                        weather_version=state.extension.get(winter_weather.FIELD))
        if name == 'dispatch':
            start = state.cities[local['payload']['source']]
            info['stock_before'] = start.grain
        if name == 'cargo_rates':
            info['loss_scale'] = logistics_rules.LOSS_SCALE
        if state is not None:
            info.update(turn=state.turn, date=[state.year, state.month, state.day], phase=state.phase)
        ident = self.order+1
        parent_id = self.active.get(id(parent), (None, None, None))[1]
        self.active[id(frame)] = (name, ident, {})
        self._append(dict(event='enter', call=ident, parent=parent_id, probe=name, **info))

    def _batch_id(self, quotes):
        entry = self.batches.get(id(quotes))
        return entry[1] if entry is not None and entry[0] is quotes else None

    def end(self, code, offset, result):
        frame = sys._getframe(1)
        tracked = self.active.pop(id(frame), None)
        if tracked is None or tracked[0] == 'frontline':
            return
        name, ident, detail = tracked
        self.counts[name+':return'] += 1
        if not self.recording:
            return
        local = frame.f_locals
        if name == 'batch':
            self.batches[id(result)] = (result, ident)
            detail.update(direct_water=local['direct_water'], keys=sorted(result),
                          excluded_routes=local.get('excluded'), prepared=local['prepared_directions'] is not None)
        elif name == 'rust_batch':
            detail.update(keys=sorted(result))
        elif name == 'capacity':
            if 'ice' in local:
                ice = local['ice']
                detail['reach_states'] = {part['reach_id']: ice.get(part['reach_id'], {}).get('state')
                    for leg in local['quote']['routes'] for part in leg.get('river_segments', ())}
        elif name == 'seasonal_meals':
            detail.update(pick(local, 'escort', 'divisor', 'out', 'back'))
            detail['safety_percent'] = winter_transport.SAFETY_PERCENT
        elif name == 'plain_supply':
            detail['divisor'] = local['denominator_units']
            detail['officer_units'] = march_supply.OFFICER_UNITS
        elif name == 'dispatch':
            detail.update(convoy=result['id'], cargo=freeze(result['cargo']),
                          bag=result['journeys'][-1]['supply']['remaining'],
                          quote=freeze(result['journeys'][-1]['quote']), stock_after=local['source'].grain)
        elif name == 'support':
            detail['ledger_sequence'] = self.ledger_position()
        if name not in ('batch', 'rust_batch', 'dispatch'):
            detail['result'] = freeze(result)
        self._append(dict(event='return', call=ident, probe=name, **detail))

    def unwind(self, code, offset, error):
        tracked = self.active.pop(id(sys._getframe(1)), None)
        if tracked is None or tracked[0] == 'frontline':
            return
        name, ident, _ = tracked
        self.counts[name+':unwind'] += 1
        if self.recording:
            self._append(dict(event='unwind', call=ident, probe=name, exception=type(error).__name__))

    def line(self, code, number):
        marker = self.probes[code][2].get(number)
        if marker is None:
            return
        frame = sys._getframe(1)
        tracked = self.active.get(id(frame))
        if tracked is None:
            return
        name, ident, detail = tracked
        local = frame.f_locals
        if marker == 'enumerate':
            row = dict(modes=list(local['modes']), batch=self._batch_id(local['quotes']),
                       quote_source='per_mode' if local['quotes'] is None else 'batch')
        elif marker == 'lookup':
            source, target, mode = local['source'].id, local['target'].id, local['mode']
            row = dict(mode=mode, key=f'{source}:{target}:{mode}', quote=freeze(local['quote']))
        elif marker == 'main_gates':
            row = pick(local, 'mode')
        elif marker == 'dedup':
            row = pick(local, 'mode', 'key', 'known')
        elif marker == 'rank':
            row = pick(local, 'mode', 'at_risk', 'days')
            row['distance_km'] = local['quote']['distance_km']
        elif marker == 'request':
            row = pick(local, 'gold_need', 'grain_need')
        elif marker == 'donor':
            row = pick(local, 'policy', 'floor', 'rations', 'quote', 'escort')
            source = local['source']
            row.update(source=source.id, stock=source.grain)
        elif marker == 'candidates':
            row = {'entries': freeze([entry[:-1] for entry in local['candidates']])}
        elif marker == 'order':
            row = pick(local, 'source_id', 'mode', 'escort', 'gold', 'grain', 'outbound_quote',
                       'selected', 'wanted', 'cargo', 'prepaid', 'return_rations')
            if 'ceiling' in local:
                row['ceiling'] = local['ceiling']
        elif marker == 'cache_inputs':
            row = pick(local, 'legs', 'ordinal', 'marks', 'ice_marks')
            # Record the exact flags passed to _route, including on prepared
            # input hits. Historical engines read the weather pool directly.
            flags = dict(local['options']) if 'options' in local else local['pool']['options']
            row['options'] = freeze(flags)
            detail['before'] = winter_forecast._route.cache_info()
        elif marker == 'cache_result':
            previous = detail.pop('before')
            after = winter_forecast._route.cache_info()
            row = dict(cache=dict(hits=after.hits-previous.hits, misses=after.misses-previous.misses),
                       projection=freeze(local['result']._asdict()))
        else:
            raise AssertionError(marker)
        self._append(dict(event='line', call=ident, probe=name, site=marker, **row))
