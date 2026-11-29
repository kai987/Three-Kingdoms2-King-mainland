"""Inject a single V3062 capture failure in an actual synthetic campaign command."""
from io import StringIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

from v3062_run import Capture, MODE_ID, need
from v305_observe import Recorder
from v3056_observation import ObservationAttempt

sys.path.insert(0, str(Path.cwd()/'tests'))
from test_remake_node_refill import NodeRefill, RELAY


def run():
    NodeRefill.setUpClass()
    fixture = NodeRefill()
    game = fixture.opening(player='observer', budget=306)
    game.state.cities[RELAY].grain = 0
    untouched = fixture.opening(player='observer', budget=306)
    untouched.state.cities[RELAY].grain = 0
    reference = game.export_save(compact=True)
    revision = game.revision
    journal = game.journal[:]
    stream = StringIO()
    recorded = Recorder(stream)
    capture = Capture()
    first = ObservationAttempt(recorded, capture)
    append = capture.append

    def interrupt(kind, body):
        append(kind, body)
        if kind == 'actual_city_loss':
            raise RuntimeError('synthetic observer write failure after real settlement')

    def invoke(attempt, campaign, commit):
        return attempt.command(campaign, 'observe_turn', {}, begin=lambda _:None, commit=commit)

    with (recorded.installed(), capture.installed(),
          patch.object(game, '_ai', side_effect=lambda state,payload:game._complete_turn(state)),
          patch.object(capture, 'append', side_effect=interrupt)):
        try:
            invoke(first, game, lambda _, rows: rows)
        except RuntimeError as exc:
            need(str(exc).startswith('synthetic observer write failure'), repr(exc))
        else:
            raise AssertionError('failed command committed')
    need(first.failure['buffers_cleared'] and not first.failure['game_advanced'] and
         first.failure['counts']['discarded_rows'] > 0 and not stream.getvalue() and
         game.export_save(compact=True) == reference and game.revision == revision and game.journal == journal,
         ('failed sidecar leaked a payment or evidence row', first.failure))
    need(sys.monitoring.get_tool(MODE_ID) is None, 'failed hook left installed')

    fresh = Capture()
    good_recorder = Recorder(StringIO())
    good = ObservationAttempt(good_recorder,fresh)
    with (good_recorder.installed(), fresh.installed(),
          patch.object(game,'_ai',side_effect=lambda state,payload:game._complete_turn(state))):
        rows = invoke(good,game,lambda _, data:data)
    with patch.object(untouched,'_ai',side_effect=lambda state,payload:untouched._complete_turn(state)):
        untouched.command('observe_turn',{},untouched.revision)
    need(good.completed == 1 and rows and all(row['commit']==1 for row in rows)
         and game.export_save() == untouched.export_save() and sys.monitoring.get_tool(MODE_ID) is None,
         'new observer changed payments, RNG or next successful command')
    print(json.dumps(dict(failure=first.failure,recovery_commits=1,unobserved_control_commits=1,
                          recovery_rows=len(rows),same_uninstrumented_save_and_rng=True,passed=True),
                     indent=2,ensure_ascii=False))


if __name__ == '__main__':
    run()
