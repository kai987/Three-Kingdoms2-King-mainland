"""Compare regenerated reports with the failed main build, from the repository root."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess

BASE = 'bf9e9b643facc831847608b713977de9bc57255d'


def pair(path):
    old = subprocess.check_output(['git', 'show', f'{BASE}:{path}'])
    return json.loads(old), json.loads(Path(path).read_bytes())


before, after = pair('docs/officer-stat-scenarios-v1.json')
fronts = runpy.run_path('source/remake/historical_fronts.py')['FRONTS']
changed = []
for old, new in zip(before['scenarios'], after['scenarios'], strict=True):
    if old.pop('opening_save_sha256') != new.pop('opening_save_sha256'):
        changed.append(new['scenario'])
assert before == after and len(after['scenarios']) == 29
assert len(changed) == 19 and set(changed) == set(fronts)

before, after = pair('game/locales/zh-hant.json')
assert before['stages'][0]['phrases'].pop('流出') == '流出'
assert before == after

before, after = pair('docs/ruler-affiliation-audit-20261027.json')
for key, name in (('locale_sha256', 'zh-hant'), ('japanese_sha256', 'messages-ja')):
    path = Path(f'game/locales/{name}.json')
    assert after[key] == sha256(path.read_bytes()).hexdigest()
    assert before.pop(key) != after.pop(key)
assert before == after
print(json.dumps(dict(baseline=BASE, changed_openings=changed,
                      other_audit_changes=0, locale_hashes_checked=2), indent=2))
