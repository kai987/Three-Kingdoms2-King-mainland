"""Restore the public 870701 campaign and authenticate all 180 ordinary turns."""
import argparse
import hashlib
import json
from pathlib import Path

from common import TOOL_ROOT, to_json
from remake.campaign import digest, verified_save_content
from v3081_observe import engine
from v3085_results import lines
from v3086_results import read
from v308_pairs import write

PROTOCOL = json.loads((TOOL_ROOT / 'docs/sea-escort-v3088/protocol.json').read_text())


def restore(root, out):
    folder = root / PROTOCOL['original']
    sums = dict(line.split('  ', 1)[::-1] for line in (root / 'SHA256SUMS').read_text().splitlines())
    for fname in ('opening.json.gz', 'turns.jsonl.gz', 'end.json.gz'):
        path = folder / fname
        assert sums[path.relative_to(root).as_posix()] == hashlib.sha256(path.read_bytes()).hexdigest()
    game = engine('227-02')
    game.load_save(read(folder / 'opening.json.gz'), 0)
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    for record in lines(folder / 'turns.jsonl.gz'):
        step = record['step']
        game.command('observe_turn', {}, game.revision)
        world = game.to_dict()
        assert (digest(world), world['rng']) == (record['world'], record['rng']), step
        rows.append(dict(step=step, world=record['world'], rng=world['rng']))
        if 124 <= step <= 138 or step in (150, 179, 180):
            write(out / f'turn-{step}.json.gz', game.export_save(compact=True))
    assert len(rows) == PROTOCOL['turns'] and world == verified_save_content(read(folder / 'end.json.gz'))['state']
    to_json(out / 'matched.json', rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    restore(args.archive, args.out)
