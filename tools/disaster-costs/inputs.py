"""Check original catalogs, GIS, and pre-change rule sources in Git."""
from hashlib import sha256
from pathlib import Path
from subprocess import check_output
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE = '112eb509cafea3bea2ecd61223580cfeb6d9f6c6'
OUTPUT = ROOT / 'docs/verification/disaster-costs/inputs.sha256'
SOURCES = ('docs/verification/map-567/districts.tsv', 'game/data/campaigns', 'game/data/supplements',
           'game/app.js', 'game/facilities.js', 'game/city-development.js', 'game/dialogue.js', 'game/events.js',
           'source/remake', 'game/config/campaigns')


def git(*args):
    return check_output(['git', *args], cwd=ROOT)


names = git('ls-tree', '-r', '--name-only', BASE, '--', *SOURCES).decode().splitlines()
lines = []
for name in names:
    if name.endswith(('.py','.js','.tsv','.json')):
        raw = git('show', f'{BASE}:{name}')
        lines.append(f'{sha256(raw).hexdigest()}  {name}\n')
expected = ''.join(lines)
if sys.argv[1:] == ['--write']:
    OUTPUT.write_text(expected,encoding='utf-8')
assert expected == OUTPUT.read_text(encoding='utf-8')
print(len(lines), 'inputs checked at',BASE)
