"""Compare the paired AI decisions, not wall time or long-run game balance."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name):
    records = {}
    for line in (ROOT / name).read_text().splitlines():
        row = json.loads(line)
        key = row['seat'], row['mode'], row.get('turn')
        assert key not in records, key
        records[key] = row
    return records


before, after = read('before.jsonl'), read('after.jsonl')
assert before.keys() == after.keys() and len(before) == 12
for seat in ('wei', 'observer'):
    key = seat, 'risk', None
    assert before[key]['governance'] == 49
    assert after[key]['governance'] == 50 and after[key]['draws'] == 0
    assert after[key]['decisions'] == [['danyang', 'governance', 1, 0]]
    assert after[key]['books_left'] == 0
    for mode in ('development', 'legacy', 'ordinary'):
        key = seat, mode, None
        assert before[key]['scans'] == [25, 13, 13]
        assert after[key]['scans'] == [1, 1, 1]
        assert len(after[key]['decisions']) == 12
        if mode == 'legacy':
            assert before[key] == dict(after[key], scans=before[key]['scans'])
    for turn in ([2] if seat == 'wei' else [2, 3, 4]):
        key = seat, 'campaign', turn
        assert before[key]['phase'] == after[key]['phase'] == ('battle' if seat == 'wei' else 'city')
        assert (before[key]['governance'], after[key]['governance']) == (49, 50)

print('12 paired samples passed. Player paused at battle. No player samples for turns 3 or 4.')
