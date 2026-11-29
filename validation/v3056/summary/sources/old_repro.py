import io
import json
from types import SimpleNamespace

from remake.campaign import GameError
from v3055_capture import Capture
from v305_observe import Recorder


class Game:
    revision = 1

    def __init__(self, recorder):
        self.recorder = recorder
        self.fail = False
        self.state = SimpleNamespace(turn=10, year=208, month=10, day=1, phase='city', cities={},
            extension={'travel': {'marches': []}, 'logistics': {'convoys': [], 'receipts': {}}})

    def command(self, action, payload, revision):
        if 17 not in self.recorder.armies.open:
            self.recorder.armies.open_episode(17, 'wei', 100, 112, 20)
        if self.fail:
            raise GameError('fixture rejection after open')
        self.state = SimpleNamespace(**dict(vars(self.state), turn=11))
        self.revision += 1


def run(fail):
    out = io.StringIO()
    recorder = Recorder(out)
    trace = Capture(probes={})
    game = Game(recorder)
    result = {}
    with recorder.installed(), trace.installed():
        def step():
            return trace.command(lambda: recorder.command(game, 'observe_turn', {}), number=1,
                                 ledger_position=lambda: recorder.sequence)
        if fail:
            prior = game.state
            game.fail = True
            try:
                step()
            except GameError as exc:
                result['after_rejection'] = dict(error=str(exc), same_world=game.state is prior,
                    revision=game.revision, committed_events=len(out.getvalue().splitlines()),
                    pending_clear=all(x.pending is None for x in (trace, recorder, recorder.audit)),
                    serial=dict(recorder.armies.serial), open=list(recorder.armies.open),
                    sequence=recorder.sequence)
            else:
                raise AssertionError('fault did not occur')
        game.fail = False
        step()
    result['result'] = [json.loads(line) for line in out.getvalue().splitlines()]
    return result


def opens(run):
    return sum(x['kind'] == 'military_request_opened' for x in run['result'])


clean, dirty = run(False), run(True)
assert dirty['after_rejection'] == {'error': 'fixture rejection after open', 'same_world': True,
    'revision': 1, 'committed_events': 0, 'pending_clear': True, 'serial': {17: 1}, 'open': [17], 'sequence': 0}
assert opens(clean) == 1 and opens(dirty) == 0
print(json.dumps({'clean': clean, 'failed_then_reused': dirty}, ensure_ascii=False, indent=2))
