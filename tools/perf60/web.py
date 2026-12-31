"""Check isolated replay receipts before comparing browser timings."""
import json
from pathlib import Path
from statistics import mean, median
import sys

root = Path(sys.argv[1])
control, candidate = (json.loads((root/(name+'.jsonl')).read_text()) for name in ('control', 'new'))
for field in ('browser', 'save_sha256', 'save_checksums', 'view_checksums', 'parity_turns'):
    assert control[field] == candidate[field], field
assert control['parity_turns'] == 6
for row in control, candidate:
    assert len(row['control_ms']) == len(row['view_checksums']) == len(row['save_checksums']) == 6
    print('Mean, median (ms)', mean(row['control_ms']), median(row['control_ms']))
print('Decrease (%)', 100 * (1 - mean(candidate['control_ms'])/mean(control['control_ms'])))
