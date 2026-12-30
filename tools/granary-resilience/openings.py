"""Test the two playable map extents of every catalog for one real AI turn."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
from observe import CampaignSession, OPTIONS, OUT


def check(sample):
    file, full = sample
    result = dict(file=file, full=full, stop='incomplete')
    try:
        ss = CampaignSession([Path('game/data')/file], record_journal=False)
        options = OPTIONS | dict(full_world=full, disaster_rules_version=20 if full else 19,
                                 public_granary_version=2, seed=18402)
        ss.command('new', options, 0)
        turn = ss.game.state.turn
        ss.command('observe_turn', {}, ss.revision)
        state = ss.game.state
        assert state.turn == turn+1
        assert state.extension['public_granary']['ai_turn'] == turn
        assert state.extension['road_disasters']['version'] == options['disaster_rules_version']
        result.update(turn=state.turn, cities=len(state.cities))
        save = ss.export_save(compact=True)
        ss.load_save(save, ss.revision)
        assert save == ss.export_save(compact=True)
        result.update(save=sha256(json.dumps(save, sort_keys=True).encode()).hexdigest(), stop='complete')
    except Exception as error:
        result['stop'] = repr(error)
    return result


if __name__ == '__main__':
    cases = json.loads(Path('game/data/campaigns/index.json').read_text())['catalogs']
    pairs = [(file, full) for file in cases for full in (False, True)]
    results = []
    with ProcessPoolExecutor(max_workers=2) as workers:
        for r in workers.map(check, pairs):
            results.append(r)
            print(len(results), r['file'], r['full'], r['stop'], flush=True)
            (OUT/'openings.json').write_text(json.dumps(results, indent=2)+'\n')
    assert results and len(pairs) == len(results) and all(r['stop']=='complete' for r in results)
