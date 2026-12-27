"""Validate the opening inputs against the frozen commit and copied survey."""
from hashlib import sha256
from pathlib import Path
from subprocess import check_output

ROOT = Path(__file__).resolve().parents[2]
BASE = '745f2f0821e149ff092675c4c59d764b24b647bd'
folder = ROOT / 'docs/verification/youzhou-kin'
for line in (folder / 'inputs.sha256').read_text().splitlines():
    expected, name = line.split('  ', 1)
    if name.startswith('docs/verification/youzhou-kin/baseline/'):
        raw = (ROOT / name).read_bytes()
    else:
        raw = check_output(['git','show',f'{BASE}:{name}'], cwd=ROOT)
    assert sha256(raw).hexdigest() == expected, name
print('Opening and artwork inputs verified against', BASE)
