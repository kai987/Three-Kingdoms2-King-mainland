"""Run from a clean checkout with MARCH_CORE_BACKEND=python PYTHONPATH=source."""
import json
import sys
from pathlib import Path
from time import perf_counter, process_time
from statistics import median
from remake.campaign import digest, verified_save_content
from remake.session import CampaignSession


def run():
    for world in (False, True):
        session = CampaignSession([Path('game/data/campaigns/208-10.json')], record_journal=False)
        session.command('new', dict(faction='observer', seed=2026, full_world=world), 0)
        for turn in range(1, 5):
            start, cpu = perf_counter(), process_time()
            session.command('observe_turn', {}, session.revision)
            wall, used = perf_counter() - start, process_time() - cpu
            checksum = digest(verified_save_content(session.export_save(compact=True)))
            print(json.dumps(dict(world=world, turn=turn, wall=wall, cpu=used, sha256=checksum)), flush=True)


def report(root):
    trials = [[list(map(json.loads, (root / f'{label}{trial}.jsonl').read_text().splitlines()))
               for trial in range(1, 4)] for label in ('base', 'new')]
    expected = [(w, i) for w in (False, True) for i in range(1, 5)]
    for group in trials:
        for sample in group:
            assert [(r['world'], r['turn']) for r in sample] == expected
            assert [r['sha256'] for r in sample] == [r['sha256'] for r in trials[0][0]]
    for w in (False, True):
        for metric in ('wall', 'cpu'):
            a, b = [median(sum(r[metric] for r in sample if r['world'] == w) / 4
                           for sample in group) for group in trials]
            print('world', w, metric, f'{a:.4f} -> {b:.4f} s/turn   {(1-b/a)*100:.1f}% faster')
            if metric == 'cpu':
                assert b < .95 * a


if __name__ == '__main__':
    report(Path(sys.argv[1])) if len(sys.argv) > 1 else run()
