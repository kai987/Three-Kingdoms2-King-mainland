"""Replay identical historical inputs on two commits, without rebasing any golden."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import gzip
import json
import sys

import test_remake_march_core as matrix
import test_remake_transport_safety as roads
from remake import officers, winter_weather

root = Path(sys.argv[1]).resolve()
assert Path(winter_weather.__file__).resolve().is_relative_to(root / 'source')
print('family\tcase\tcheckpoint\tturn\trng_state\tdraws\tdigest')


def write(family, case, stage, turn, rng, value):
    print(family, case, stage, turn, rng['state'], rng['draws'], roads.digest(value), sep='\t', flush=True)


# The fixed march input explicitly expects the original profiles, before the
# two ability reviews. Keep the fixture's own 115-city check intact.
with matrix.using_backend('python'), patch.object(officers, 'ADJUSTMENTS', {}):
    for case in matrix.CASES:
        result = matrix.campaign_result(case)
        assert result['before'] == result['preview']
        for stage in ('before','preview','queued','arrived'):
            row = result[stage]
            write('march', case[0], stage, row['turn'], row['rng'], row)

# Use current officer rules here. Record actual state without normalising
# any differences out, across all turns of the four archived relief cases.
fixtures = Path('tests/fixtures/route-safety-v3053')
index = json.loads((fixtures/'index.json').read_bytes())
turns = json.loads((fixtures/'map-546.json').read_bytes())
ai = roads.strategic_ai
open_queue = ai._open_ai_queue


def archived_queue(game, state):
    open_queue(game, state)
    state.extension['ai_attacks'] = 0


for name, case in index.items():
    with ExitStack() as stack:
        stack.enter_context(patch.object(ai, '_open_ai_queue', side_effect=archived_queue))
        stack.enter_context(patch.object(ai, 'leading_faction_cities', return_value={}))
        flags = dict(army=True, recovery=True)
        if case['strategy'] == 212:
            flags['candidate'] = dict(occupation=True, after_six=60, no_source=55)
            stack.enter_context(patch.object(roads.war_recovery, 'LATER', 60))
            stack.enter_context(patch.object(roads.war_recovery, 'UNFUNDED', 55))
        stack.enter_context(roads.logistics_strategy.experiment(4, **flags))
        blob = (fixtures/(name+'.json.gz')).read_bytes()
        assert sha256(blob).hexdigest() == case['input_sha256']
        game = roads.Headless(roads.Catalog(Path('game/data/campaigns')/(case['scenario']+'.json')),
                              record_journal=False)
        game.load_save(json.loads(gzip.decompress(blob)), 0)
        for row in turns[name]:
            game.command(row['action'], {}, game.revision)
            doc = game.to_dict()
            assert doc['turn'] == row['turn']
            write('safety', name, row['action'], doc['turn'], doc['rng'], doc)
