"""Run from repository root with PYTHONPATH=source. Never save the timed run into the game."""
import hashlib
import json
from pathlib import Path
from time import perf_counter_ns
from remake import march_core
from remake.session import CampaignSession


def wire(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


for run in range(3):
    for faction in ('shi_xie', 'observer'):
        observer = faction == 'observer'
        session = CampaignSession([Path('game/data/campaigns/208-10.json')], record_journal=False)
        session.command('new', dict(faction=faction, seed=2026, full_world=observer), 0)
        initial = digest(wire(session.export_save()))
        for turn in range(6):
            start = perf_counter_ns()
            result = session.command('observe_turn' if observer else 'end_turn', {}, session.revision)
            views = [wire(result)]
            if not observer:
                views.append(wire(session.command('ai', {'turn': session.game.state.turn}, session.revision)))
                for _ in range(100):
                    state = session.game.state
                    if state.phase == 'city':
                        break
                    if state.phase == 'arrivals':
                        views.append(wire(session.command('arrivals', {}, session.revision)))
                    elif state.phase == 'result':
                        views.append(wire(session.command('settle', {'battle_id': state.battle['id']}, session.revision)))
                    else:
                        raise ValueError(state.phase)
            assert session.game.state.phase == 'city', session.game.state.phase
            view = b'\n'.join(views)
            save = wire(session.export_save())
            elapsed = perf_counter_ns() - start
            state = session.game.state
            print(json.dumps(dict(run=run, faction=faction, step=turn, date=[state.year,state.month,state.day],
                                  initial=initial, engine=march_core.backend_status()['engine'],
                                  view=digest(view), save=digest(save), rng=[state.rng.state, state.rng.draws],
                                  ns=elapsed)), flush=True)
