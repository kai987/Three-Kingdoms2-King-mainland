"""Observe actual global eligibility entries and keep detailed Bajun spans."""
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from dis import opname
from pathlib import Path

from v3072_trace import ObservationError, SNAPSHOTS, Trace, fields_at, registered
from v3073_bindings import LOGISTICS, QUEUE, ROOT
from v3073_protocol import legacy_binding

AUTO = LOGISTICS + 'auto_dispatch_city'
PREVIEW = LOGISTICS + 'preview'
TRANSFER = LOGISTICS + '_auto_transfer_city'
PRESENT = LOGISTICS + '_present_count'
SAFE = LOGISTICS + '_safe_quote'
ELIGIBLE = LOGISTICS + '_eligible'
RATIONS = LOGISTICS + '_rations'
DANGEROUS = LOGISTICS + '_dangerous'
CITY_FIELDS = ('gold', 'grain', 'reserves')


def snapshot(state, city):
    current = state.cities[city]
    return {**{key: getattr(current, key) for key in CITY_FIELDS},
            'orders': state.extension['command_books']['factions'][current.owner]['used'],
            'march_counter': state.extension['travel']['counter'],
            'convoy_count': len(state.extension['logistics']['convoys']),
            'roster': list(current.roster.officer_ids),
            'dispatch_mark': state.extension['logistics']['cities'][city]['last_dispatch_turn'],
            'rng': [state.rng.state, state.rng.draws]}


def brief_march(row):
    return {**{key: deepcopy(row[key]) for key in ('id', 'owner', 'source', 'target', 'officers', 'kind',
                                                  'departure_turn', 'arrival_turn', 'departure_troops')},
            'path': list(row['quote']['path']), 'tick': row['supply']['start_tick'],
            'loaded': row['supply']['loaded']}


class EligibilityTrace(Trace):
    def __init__(self, binding, *, scope, anchor=lambda: 0):
        legacy, mapping = legacy_binding()
        super().__init__(legacy, scope=scope, anchor=anchor)
        self.watched = registered(dict(observers=binding['global_observers']))
        self.paths_global = {key: ROOT / spec['file'] for key, spec in self.watched.items()}
        self.snapshot_lines = {str(new) for old, new in mapping[TRANSFER]['markers'].items()
                               if old in SNAPSHOTS['_auto_transfer_city']}
        self.global_frames = {}
        self.calls = []
        self.global_counts = Counter()

    def begin(self, case, arm, command):
        super().begin(case, arm, command)
        if self.global_frames:
            raise ObservationError('An eligibility span was left open')
        self.calls = []
        self.global_counts = Counter()

    def end(self):
        report = super().end()
        if self.global_frames:
            raise ObservationError('An eligibility span was left open')
        return dict(report, eligibility_counts=dict(self.global_counts),
                    eligibility_registered=['.'.join(key[:2]) for key in self.watched])

    def _line(self, frame, call):
        previous = len(self.rows)
        super()._line(frame, call)
        if (call['label'] == TRANSFER and str(frame.f_lineno) in self.snapshot_lines
                and len(self.rows) > previous and 'raw' not in self.rows[-1]):
            self.rows[-1]['raw'] = self._raw(call)

    def _bind(self, frame):
        code = frame.f_code
        key = (frame.f_globals.get('__name__'), code.co_qualname, code.co_firstlineno)
        spec = self.watched.get(key)
        if spec is None:
            return
        label = '.'.join(key[:2])
        parent = self.global_frames.get(frame.f_back)
        if label != AUTO and parent is None:
            return
        if Path(code.co_filename).resolve() != self.paths_global[key]:
            raise ObservationError(('Wrong runtime path', key))
        local = frame.f_locals
        if label == AUTO:
            state, city = local['state'], local['city_id']
            caller = frame.f_back
            row = dict(case=self.case, arm=self.arm, command=self.command, turn=state.turn, phase=state.phase,
                       ordinal=len(self.calls)+1, city=city, owner=state.cities[city].owner,
                       parent=dict(module=caller.f_globals.get('__name__'), name=caller.f_code.co_qualname,
                                   line=caller.f_lineno),
                       non_grain=local['non_grain'], preview=[], transfers=[], entry_anchor=self.anchor())
            self.calls.append(row)
            root, transfer = row, None
        else:
            root, transfer = parent['root'], parent['transfer']
            if label == PREVIEW and parent['label'] == AUTO:
                pass
            elif label == TRANSFER and parent['label'] == AUTO:
                transfer = dict(entry_anchor=self.anchor(), invoked_at=frame.f_back.f_lineno,
                                calculations=[], marks={})
                root['transfers'].append(transfer)
            elif transfer is None:
                return
        self.global_counts[label+':entered'] += 1
        self.global_frames[frame] = dict(label=label, root=root, transfer=transfer,
                                         labels={line: name for name, line in spec['labels'].items()})

    def _monitor_event(self, frame, event, value):
        call = self.global_frames[frame]
        root, transfer, label = call['root'], call['transfer'], call['label']
        local = frame.f_locals
        if event == 'line':
            mark = call['labels'].get(frame.f_lineno)
            if mark is None:
                return
            coordinate = dict(line=frame.f_lineno, anchor=self.anchor())
            if label == AUTO:
                if mark == 'candidate':
                    root['candidate'] = dict(coordinate, before=snapshot(local['state'], root['city']))
                elif mark == 'floors':
                    policy = local['policy']
                    root['candidate']['floors'] = {
                        field: [getattr(local['source'], field), policy['reserve_'+field]] for field in CITY_FIELDS}
                else:
                    root['candidate']['passed_floors'] = coordinate
            elif label == TRANSFER:
                if mark in ('inbound', 'travel', 'risk'):
                    coordinate['target'] = local['target'].id
                if mark == 'slots':
                    coordinate.update(fields_at(local, ('inbound', 'wanted', 'room', 'slots')))
                    coordinate['reserve_officers'] = local['policy']['reserve_officers']
                if mark == 'crew':
                    coordinate['chosen'] = list(local['chosen'])
                transfer['marks'][mark] = coordinate
            elif label == QUEUE:
                transfer['created'] = dict(coordinate, **brief_march(local['row']))
        elif event == 'exception':
            call['exception'] = value[0].__qualname__
        elif event == 'return':
            normal = opname[frame.f_code.co_code[frame.f_lasti]] in ('RETURN_VALUE', 'RETURN_CONST')
            self.global_counts[label + (':normal' if normal else ':exception')] += 1
            result = dict(line=frame.f_lineno, anchor=self.anchor(), outcome='normal' if normal else 'exception')
            if not normal:
                result['exception'] = call.get('exception')
            if label == AUTO:
                root['result'] = dict(result, value=value)
                if 'candidate' in root:
                    root['candidate']['after'] = snapshot(local['state'], root['city'])
            elif label == PREVIEW:
                root['preview'].append(dict(result, reason=value[1] if normal else None))
            elif label == TRANSFER:
                transfer['result'] = dict(result, value=value)
            elif label != QUEUE:
                observed = value if label in (PRESENT, ELIGIBLE, RATIONS, DANGEROUS) else value is not None
                facts = dict(function=label, **result, value=observed)
                if label == PRESENT and 'busy' in local:
                    facts['absent_from_source'] = [ident for ident in local['source'].roster.officer_ids
                                                   if ident in local['busy']]
                if label == RATIONS:
                    facts['people'] = list(local['ids'])
                transfer['calculations'].append(facts)
            del self.global_frames[frame]

    def _trace(self, frame, event, value):
        if self.command is None:
            return None
        try:
            if event == 'call':
                self._bind(frame)
                detail = super()._trace(frame, event, value)
                return self._trace if detail is not None or frame in self.global_frames else None
            global_active = frame in self.global_frames
            if global_active:
                self._monitor_event(frame, event, value)
            if frame in self.frames:
                super()._trace(frame, event, value)
            return self._trace
        except Exception as exc:
            if self.failure is None:
                self.failure = dict(type=type(exc).__name__, message=str(exc), source=frame.f_code.co_qualname,
                                    line=frame.f_lineno, event=event)
            raise

    @contextmanager
    def installed(self):
        try:
            with super().installed():
                yield self
        finally:
            self.global_frames.clear()
