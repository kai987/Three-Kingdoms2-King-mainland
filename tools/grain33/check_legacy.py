"""Flag every new failure. A matched old digest discrepancy stays a discrepancy."""
from pathlib import Path
import re
import sys


def signature(path):
    log = Path(path).read_text()
    assert re.search(r'^Ran [1-9]\d* tests? in ', log, re.M)
    if log.rstrip().endswith('OK'):
        return []
    assert not re.search(r'^ERROR:|unexpected success|^FAILED .*errors=',log,re.M)
    records = re.findall(r"^FAIL: (.+?)\n-+\n(.*?)(?=\n={10,}|\n-{10,})",log,re.S|re.M)
    assert records and log.rstrip().endswith(f'FAILED (failures={len(records)})')
    for name, details in records:
        assert name.startswith("test_archived_safe_receipt_boundaries_through_real_observer_commands (")
        assert len(re.findall(r"^[-+]  'state': '[a-f0-9]{64}'",details,re.M)) == 2
    return records


if __name__ == '__main__':
    baseline, candidate = map(signature, sys.argv[1:])
    if candidate != baseline:
        raise SystemExit('Failure set or receipt digest differs from baseline')
    print(f'{len(candidate)} unchanged historical digest failures, no new failures')
