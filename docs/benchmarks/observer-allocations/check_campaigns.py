"""Check every domain receipt from both long replays and verify annual reloads."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

def compare(a, b):
    report = {}
    for label, turns, saves in [('long',720,21), ('cold',180,6)]:
        raw = (a / f'{label}.jsonl').read_bytes()
        assert raw == (b / f'{label}.jsonl').read_bytes(), label
        lines = [json.loads(line) for line in raw.splitlines()]
        start, end = lines[0], lines[-1]
        assert len(lines) == turns+2 and start['turns'] == end['completed'] == turns
        assert sum('state_checksum' in row for row in lines) == saves
        previous = Path(__file__).resolve().parent.parent/'observer-physical'/f'{label}-control.jsonl.gz'
        prior = gzip.decompress(previous.read_bytes())
        report[label] = dict(**start, **end, reloads=saves, sha256=sha256(raw).hexdigest(),
                             also_matches_archived_rows=[json.loads(r) for r in prior.splitlines()] == lines)
    return report

if __name__ == '__main__':
    print(json.dumps(compare(*map(Path, sys.argv[1:])), indent=2))
