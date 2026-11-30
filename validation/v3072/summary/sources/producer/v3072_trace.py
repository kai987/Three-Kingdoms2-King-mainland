"""Read-only, source-bound observer for the domestic transfer evidence window."""
from collections import Counter
from contextlib import contextmanager
from dis import opname
from hashlib import sha256
from pathlib import Path
import sys
from types import CodeType

from v3071_inputs import ROOT, canonical


class ObservationError(RuntimeError):
    """The evidence is incomplete even if the game itself accepted the operation."""


def attributes(value):
    if type(value).__module__.startswith('remake.'):
        return getattr(value, '__dict__', {})
    return {}


def project(value):
    """Copy actual values. Never resolve a property or iterate a lazy result."""
    if value is None or type(value) in (bool, str, int, float):
        return value
    if isinstance(value, dict):
        if all(type(key) is str for key in value):
            return {key: project(item) for key, item in value.items()}
        return {'map_items': [[project(key), project(item)] for key, item in value.items()]}
    if type(value) in (list, tuple):
        return [project(item) for item in value]
    if type(value) in (set, frozenset):
        return {'unordered': sorted(map(project, value), key=canonical)}
    fields = attributes(value)
    label = type(value).__name__
    if label == 'City':
        return {key: project(fields[key]) for key in ('id', 'owner', 'gold', 'grain', 'reserves')}
    if label == 'FactionEconomyPlan':
        return {'type': label, 'owner': fields['owner'], 'cities_in_order': list(fields['cities'])}
    if label == 'Forecast':
        return {key: project(fields[key]) for key in ('monthly', 'zero_in', 'gaps', 'reserve', 'late_gap')
                if key in fields}
    return {'opaque_type': type(value).__qualname__, 'opaque_module': type(value).__module__}


def unit_row(row):
    journey = row.get('journeys', [row])[-1]
    return {**{key: row.get(key) for key in
               ('id', 'owner', 'source', 'target', 'kind', 'officers', 'status', 'cargo', 'regional', 'departure_troops')},
            'path': journey.get('quote', {}).get('path'), 'arrival_turn': journey.get('arrival_turn'),
            'supply': {key: journey.get('supply', {}).get(key) for key in ('loaded', 'remaining', 'start_tick')}}


def raw_state(state, scope):
    extension = state.extension
    owner, source = scope['owner'], scope['source']
    city_ids = (source, scope['target'], scope['purchase_target'])
    logistics = extension.get('logistics', {})
    domestic = extension.get('domestic', {})
    books = extension.get('command_books', {}).get('factions', {}).get(owner, {})
    people = set(scope['officers'])
    convoys = [row for row in logistics.get('convoys', ()) if row['owner'] == owner and (
        row['source'] == source or people.intersection(row['officers']))]
    marches = [row for row in extension.get('travel', {}).get('marches', ()) if row['owner'] == owner and (
        row['source'] == source or people.intersection(row['officers']))]
    regional = extension.get('regional_market', {}).get('orders', {})
    officers = {}
    for key in scope['officers']:
        if key in state.officers:
            officer = state.officers[key]
            officers[key] = dict(faction=officer.faction_id, alive=officer.alive, health=officer.health,
                                 troops=officer.troops, action_turn=extension.get('officer_actions', {}).get(str(key)),
                                 convoy=[row['id'] for row in convoys if key in row['officers']],
                                 march=[row['id'] for row in marches if key in row['officers']])
    return project(dict(
        cities={key: dict(city=state.cities[key], roster=state.cities[key].roster.officer_ids,
                          logistic=logistics.get('cities', {}).get(key),
                          receipt_until=logistics.get('receipts', {}).get('city:'+key),
                          last_auto_turn=domestic.get('cities', {}).get(key, {}).get('last_auto_turn'))
                for key in city_ids if key in state.cities},
        command_books={key: books[key] for key in ('total', 'used') if key in books} |
                      {'order_count': len(books.get('orders', ())), 'last_order': books.get('orders', [None])[-1]
                       if books.get('orders') else None},
        dispatches_303=extension.get('transport_capacity', {}).get('dispatches', {}).get(source),
        capacity_version=extension.get('transport_capacity_rules_version'),
        coordination_version=extension.get('transport_coordination_rules_version'),
        people=officers, convoys=list(map(unit_row, convoys)), marches=list(map(unit_row, marches)),
        regional_orders=[row for row in regional.values() if row['owner'] == owner and row['source'] == source]))


def registered(protocol, root=ROOT):
    """Check code identities without importing it or disturbing installed wrappers."""
    compiled = {}
    table = {}
    for spec in protocol['observers']:
        path = root / spec['file']
        if path not in compiled:
            data = path.read_bytes()
            if sha256(data).hexdigest() != spec['sha256']:
                raise ObservationError(f'Source changed: {spec["file"]}')
            code = compile(data, str(path), 'exec')
            by_name = {}
            todo = [code]
            while todo:
                entry = todo.pop()
                by_name[entry.co_qualname, entry.co_firstlineno] = entry
                todo.extend(value for value in entry.co_consts if isinstance(value, CodeType))
            compiled[path] = (by_name, data.decode().splitlines())
        by_name, lines = compiled[path]
        identity = (spec['qualname'], spec['first'])
        code = by_name.get(identity)
        if (code is None or any(lines[int(line)-1].strip() != marker['statement']
                                for line, marker in spec['markers'].items())):
            raise ObservationError(f'Invalid binding: {spec["module"]}.{identity}')
        key = (spec['module'], *identity)
        if key in table:
            raise ObservationError(f'Duplicate binding: {key}')
        table[key] = spec
    return table


def city_id(value):
    return value if type(value) is str else attributes(value).get('id')


def context(locals_):
    inst = attributes(locals_.get('self'))
    state = locals_.get('state', inst.get('state'))
    order = locals_.get('order')
    order = order if isinstance(order, dict) else locals_.get('payload')
    order = order if isinstance(order, dict) else {}
    city = locals_.get('source') or locals_.get('city')
    source = locals_.get('city_id') or city_id(city) or order.get('source')
    owner = locals_.get('owner') or inst.get('owner') or order.get('owner') or attributes(city).get('owner')
    if owner is None and state is not None and source in state.cities:
        owner = state.cities[source].owner
    return state, owner, source, inst


def fields_at(locals_, names):
    return {name: project(locals_[name]) for name in names if name in locals_}


SNAPSHOTS = {
    'run_automatic': {'817', '818', '820', '826', '885', '886'},
    'preview': {'711', '718', '742', '744', '745'},
    '_auto_transfer_city': {'1485', '1490', '1494', '1496', '1497'},
    'TravelCampaign._queue_march': {'396', '398', '411'},
    'dispatch': {'1101', '1106', '1107', '1108', '1134', '1135', '1139'},
    'start': {'83', '85', '98', '105', '109'},
    '_settle_grain_trade': {'423', '424', '431', '438'},
    'record_dispatch': {'80', '82'},
}
SNAPSHOT_EDGES = {'auto_dispatch_city', 'preview', '_auto_transfer_city', 'dispatch',
                  'TravelCampaign._queue_march', 'start', 'record_dispatch', '_settle_grain_trade'}
PROCUREMENT_SOURCE_FILTERS = {'159', '165', '176', '182', '186', '201', '212', '221',
                              '225', '230', '239', '250', '260', '266'}


class Trace:
    def __init__(self, protocol, *, scope=None, anchor=lambda: 0):
        self.table = registered(protocol)
        self.paths = {key: str(ROOT / spec['file']) for key, spec in self.table.items()}
        self.scope = protocol['scope'] if scope is None else scope
        self.anchor = anchor
        self.frames = {}
        self.sequence = 0
        self.command = None
        self.case = self.arm = None
        self.rows = []
        self.counts = Counter()
        self.failure = None

    @contextmanager
    def installed(self):
        if sys.gettrace() is not None:
            raise ObservationError('Another Python trace is installed')
        sys.settrace(self._trace)
        try:
            yield
        finally:
            sys.settrace(None)
            self.frames.clear()
            self.command = None

    def begin(self, case, arm, command):
        if self.command is not None or self.frames or self.failure:
            raise ObservationError('Observer already active or incomplete')
        self.case, self.arm, self.command = case, arm, command
        self.rows, self.counts = [], Counter()

    def end(self):
        report = dict(case=self.case, arm=self.arm, command=self.command, counts=dict(self.counts),
                      registered=[f'{module}.{name}' for module, name, _ in self.table],
                      spans_open=len(self.frames), failure=self.failure)
        self.command = None
        if self.frames or self.failure:
            raise ObservationError(report)
        return report

    def _parent(self, frame):
        while frame is not None:
            parent = self.frames.get(frame)
            if parent is not None:
                return parent
            frame = frame.f_back
        return None

    def _call(self, frame):
        code = frame.f_code
        key = (frame.f_globals.get('__name__'), code.co_qualname, code.co_firstlineno)
        spec = self.table.get(key)
        if spec is None:
            return None
        if str(Path(code.co_filename).resolve()) != self.paths[key]:
            raise ObservationError(f'Runtime source does not match binding: {key}')
        label = '.'.join(key[:2])
        self.counts[label + ':seen'] += 1
        parent = self._parent(frame.f_back)
        local = frame.f_locals
        state, owner, source, inst = context(local)
        role = spec['scope']
        if role == 'child' and parent and (parent['owner'] == self.scope['owner'] or
                                           parent['source'] == self.scope['source']):
            state = state if state is not None else parent['state']
            owner, source = owner or parent['owner'], source or parent['source']
        if spec['qualname'] == 'can_spend' and not (
            parent and parent['owner'] == self.scope['owner'] or
            parent and parent['spec']['scope'] == 'root' and frame.f_back.f_lineno in (1045, 1079, 1088, 1093)
        ):
            return None
        active = (role == 'root' or
                  role in ('owner', 'planner', 'entity') and owner == self.scope['owner'] or
                  role == 'city' and source == self.scope['source'] and owner == self.scope['owner'] or
                  role == 'child' and parent and owner == self.scope['owner'])
        if not active:
            return None
        if state is None:
            raise ObservationError(f'Scoped state missing for {label}')
        self.counts[label + ':entered'] += 1
        caller = frame.f_back
        call = dict(id=self.sequence + 1, spec=spec, state=state, owner=owner, source=source, label=label,
                    parent=parent['id'] if parent else None,
                    caller=dict(module=caller.f_globals.get('__name__'), name=caller.f_code.co_qualname,
                                line=caller.f_lineno))
        self.frames[frame] = call
        details = dict(params=fields_at(local, spec['arguments']))
        if role == 'planner':
            details['planner'] = fields_at(inst, ('owner', 'automatic', 'coordinated', 'decision', 'posts'))
        if spec['qualname'] in SNAPSHOT_EDGES or spec['qualname'] in ('spend', 'dispatch_blocker', 'can_spend'):
            details['raw'] = self._raw(call)
        self._emit(call, 'call', frame.f_lineno, **details)
        return self._trace

    def _raw(self, call):
        if call['spec']['qualname'] == 'can_spend':
            row = call['state'].extension.get('command_books', {}).get('factions', {}).get(call['owner'], {})
            return project({key: row[key] for key in ('total', 'used') if key in row})
        return raw_state(call['state'], self.scope)

    def _emit(self, call, event, line, **details):
        self.sequence += 1
        state = call['state']
        self.rows.append(dict(case=self.case, arm=self.arm, command=self.command, sequence=self.sequence,
            legacy_anchor=self.anchor(), turn=state.turn, phase=state.phase, event=event, line=line,
            function=call['label'], call_id=call['id'], parent=call['parent'], caller=call['caller'],
            owner=call['owner'], source=call['source'], **details))

    def _line(self, frame, call):
        number = str(frame.f_lineno)
        name = call['spec']['qualname']
        marker = call['spec']['markers'].get(number)
        if marker is None:
            return
        local = frame.f_locals
        if call['spec']['scope'] == 'root':
            owner = local.get('owner') if frame.f_lineno >= 1107 else attributes(local.get('city')).get('owner')
            if owner != self.scope['owner']:
                return
        if name == 'run_automatic' and number in ('817', '818', '820', '885', '886'):
            if local.get('key') != self.scope['source']:
                return
        selected = marker['locals']
        if name == 'Planner.options' and 'city' in selected:
            if city_id(local.get('city')) != self.scope['source']:
                if number not in PROCUREMENT_SOURCE_FILTERS:
                    return
                selected = ('city', 'reason') if number == '182' else ('city',)
        values = fields_at(local, selected)
        if name == 'procure' and number in ('280', '284', '289'):
            values.update(fields_at(local, ('key', 'target', 'row')))
            if 'key' in local:
                values['budget_market_affordable'] = local['plan'].budgets[local['key']]['market_affordable']
        details = dict(statement=marker['statement'], locals=values)
        if number in SNAPSHOTS.get(name, ()):
            details['raw'] = self._raw(call)
        self._emit(call, 'line', frame.f_lineno, **details)

    def _trace(self, frame, event, arg):
        if self.command is None:
            return None
        try:
            if event == 'call':
                return self._call(frame)
            call = self.frames[frame]
            if event == 'line':
                self._line(frame, call)
            elif event == 'exception':
                error_type, error, _ = arg
                call['exception'] = dict(type=error_type.__qualname__, args=project(error.args))
                self._emit(call, 'exception', frame.f_lineno, **call['exception'])
            elif event == 'return':
                operation = opname[frame.f_code.co_code[frame.f_lasti]]
                if operation in ('RETURN_VALUE', 'RETURN_CONST'):
                    details = dict(outcome='normal', value=project(arg))
                else:
                    if 'exception' not in call:
                        raise ObservationError((call['label'], operation, 'Unexplained unwind'))
                    details = dict(outcome='exception', exception=call['exception'])
                if call['spec']['qualname'] in SNAPSHOT_EDGES or call['spec']['qualname'] == 'spend':
                    details['raw'] = self._raw(call)
                self.counts[call['label'] + ':' + details['outcome']] += 1
                self._emit(call, 'return', frame.f_lineno, operation=operation, **details)
                del self.frames[frame]
            return self._trace
        except Exception as exc:
            self.failure = dict(type=type(exc).__name__, message=str(exc), source=frame.f_code.co_qualname,
                                line=frame.f_lineno, event=event)
            raise ObservationError(self.failure) from exc
