"""Fixed-seed, complete command replay. Collect fingerprints outside the timed region."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from remake.session import CampaignSession

CASES = [
    ('campaigns/208-10', False, 'shi_xie'),
    ('campaigns/208-10', True, 'liu_zhang'),
    ('campaigns/208-10', False, 'observer'),
    ('campaigns/208-10', True, 'observer'),
    ('supplements/279-11', True, 'observer'),
]


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True,
                             allow_nan=False).encode()).hexdigest()


def replay(name, world, faction):
    session = CampaignSession([Path('game/data', name + '.json')], record_journal=False)
    key = name.split('/')[1] + ('-world-' if world else '-standard-') + faction
    session.command('new', dict(faction=faction, seed=2026, full_world=world), 0)
    initial = session.export_save(compact=True)
    session.load_save(initial, session.revision)
    assert session.export_save(compact=True) == initial
    previous = digest(initial)
    for turn in range(1, 5):
        commands, views, wall, cpu = [], [], 0, 0
        while session.game.state.turn == turn:
            phase = session.game.state.phase
            command = {'city': 'observe_turn' if faction == 'observer' else 'end_turn',
                       'ai': 'ai', 'arrivals': 'arrivals', 'result': 'settle'}.get(phase)
            if not command or len(commands) >= 50:
                raise RuntimeError((key, turn, phase, commands))
            args = {'turn': turn} if command == 'ai' else {}
            if command == 'settle':
                args = {'battle_id': session.game.state.battle['id']}
            commands.append(command)
            start, used = perf_counter_ns(), process_time_ns()
            view = session.command(command, args, session.revision)
            wall += perf_counter_ns() - start
            cpu += process_time_ns() - used
            views.append(digest(view))
        state = session.game.state
        assert state.turn == turn+1 and state.completed_ai_turns.count(turn) == 1
        saved = digest(session.export_save(compact=True))
        print(json.dumps(dict(case=key, turn=turn, commands=commands, input=previous, views=views,
                              save=saved, rng=vars(state.rng), wall_ns=wall, cpu_ns=cpu)), flush=True)
        previous = saved


if __name__ == '__main__':
    for params in CASES:
        replay(*params)
