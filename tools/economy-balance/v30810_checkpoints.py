"""Rebuild authentic pre-decision saves and verify each completed turn against V3089."""
import argparse
import hashlib
import json
from pathlib import Path

from common import to_json
from remake.campaign import digest
from v3081_analysis import events_at
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write


def rebuild(archive, output, case, lane):
    folder = archive / 'raw/paired' / lane / case
    opening = folder / 'opening.json.gz'
    checksums = dict(line.split('  ', 1)[::-1] for line in (archive / 'SHA256SUMS').read_text().splitlines())
    for path in (opening, folder / 'observation/events.jsonl.gz'):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == checksums[path.relative_to(archive).as_posix()]
    with events_at(folder / 'observation') as events:
        turns = [json.loads(line)['data'] for line in events if b'"stream":"run"' in line]
    directory = output / case / lane
    directory.mkdir(parents=True, exist_ok=True)
    game = engine(case[:6])
    game.load_save(read(opening), 0)
    chibi = case.startswith('208')
    targets = {124, 141, 148, 153, 167} if not chibi else set(range(1, 121, 5)) | set(range(108, 121))
    history = []
    for reference in turns[:max(targets)]:
        turn = game.state.turn
        if turn in targets:
            write(directory / f'before-{turn}.json.gz', game.export_save(compact=True))
        game.command('observe_turn', {}, game.revision)
        world = game.to_dict()
        assert digest(world) == reference['world'] and world['rng'] == reference['rng'], turn
        world['extension'].pop('monsoon_cargo_rules_version', None)
        city = game.state.cities['wuling']
        history.append(dict(turn=turn, normalized_world=digest(world), rng=world['rng'],
                            wuling=[city.owner, city.grain, city.gold]))
    to_json(directory / 'verified-turns.json', history)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('case', choices=['227-02-890901', '208-10-890902'])
    parser.add_argument('lane', choices=['candidate', 'release'])
    args = parser.parse_args()
    rebuild(args.archive, args.output, args.case, args.lane)
