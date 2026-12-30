"""Fail-stop boundary for the real diagnostic, ledger and campaign composition."""
from dataclasses import fields, is_dataclass
from hashlib import sha256
import json


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def _value(value):
    if is_dataclass(value):
        return {field.name: _value(getattr(value, field.name)) for field in fields(value)
                if field.name != 'observer'}
    if isinstance(value, dict):
        return sorted(((_value(key), _value(item)) for key, item in value.items()),
                      key=lambda pair: canonical(pair[0]))
    if isinstance(value, (set, frozenset)):
        return sorted(map(_value, value), key=canonical)
    if isinstance(value, (list, tuple)):
        return list(map(_value, value))
    return value


def observer_receipt(recorder):
    """Fingerprint all semantic fields and verify the live callback bindings."""
    assert recorder.armies.observer.__self__ is recorder
    assert recorder.armies.observer.__func__ is recorder.military_event.__func__
    assert all(episode.observer == recorder.armies.observer for episode in recorder.armies.open.values())
    assert recorder.audit.writes is recorder and recorder.audit.stamp == recorder.stamp
    groups = {
        'recorder': (recorder, {'stream', 'pending', 'invalidated', 'armies', 'audit'}),
        'armies': (recorder.armies, {'observer'}),
        'audit': (recorder.audit, {'writes', 'stamp', 'pending'}),
    }
    return {label: {name: sha256(canonical(_value(value)).encode()).hexdigest()
                    for name, value in vars(obj).items() if name not in excluded}
            for label, (obj, excluded) in groups.items()}


def world_position(game):
    return {'revision': game.revision, 'turn': game.state.turn}


class ObservationAttempt:
    """Any failed command invalidates all attached observers and output streams."""
    def __init__(self, recorder, capture):
        self.recorder = recorder
        self.capture = capture
        self.completed = 0
        self.failure = None
        self.stage = None

    def command(self, game, action, payload, *, begin, commit):
        self.recorder.require_usable()
        number = self.completed + 1
        before = world_position(game)
        previous = game.state
        try:
            self.stage = 'original_begin'
            begin(number)
            self.stage = 'game_and_legacy_output'
            rows = self.capture.command(lambda: self.recorder.command(game, action, payload),
                                        number=number, ledger_position=lambda: self.recorder.sequence)
            self.stage = 'evidence_commit'
            result = commit(number, rows)
        except BaseException as exc:
            self.recorder.invalidate()
            after = world_position(game)
            self.failure = dict(command=number, stage=self.stage, type=type(exc).__name__,
                                before=before, after=after, game_advanced=previous is not game.state or before != after,
                                last_verified_command=self.completed,
                                counts=self.capture.failed_counts if self.stage=='game_and_legacy_output'
                                       else self.capture.last_counts if self.stage=='evidence_commit' else {},
                                buffers_cleared=all(item.pending is None for item in
                                                    (self.recorder, self.recorder.audit, self.capture)))
            raise
        self.completed = number
        self.stage = None
        return result
