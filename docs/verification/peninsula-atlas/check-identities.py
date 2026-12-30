"""Recheck both opening digests, allowing only the declared local identity fields."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
from unittest.mock import patch

from remake import local_staff
from remake.session import CampaignSession

BASE = 'c83711f2795570d5baac9efeb46209aa6c80275f'
REPORT = Path('docs/officer-stat-scenarios-v1.json')


def opening(session, row):
    session.command('new', dict(scenario=row['scenario'], faction=row['player'], seed=row['seed']),
                    session.revision)
    saved = session.export_save()
    raw = json.dumps(saved, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    assert sha256(raw.encode()).hexdigest() == row['opening_save_sha256'], row['scenario']
    return saved['state']


def differences(a, b, path=()):
    if a == b:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(a.keys() | b.keys()):
            if key not in a or key not in b:
                yield path + (key,)
            else:
                yield from differences(a[key], b[key], path + (key,))
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from differences(x, y, path + (str(i),))
    else:
        yield path


def main():
    before = json.loads(check_output(['git', 'show', f'{BASE}:{REPORT.as_posix()}']))
    after = json.loads(REPORT.read_bytes())
    index = json.loads(Path('game/data/campaigns/index.json').read_bytes())
    session = CampaignSession([Path('game/data') / filename for filename in index['catalogs']])
    assert len(before['scenarios']) == len(after['scenarios']) == 29
    assert before | {'scenarios': after['scenarios']} == after
    touched = 0
    for previous, current in zip(before['scenarios'], after['scenarios'], strict=True):
        assert previous | {'opening_save_sha256': current['opening_save_sha256']} == current
        with patch.object(local_staff, 'locale', return_value=None):
            old = opening(session, previous)
        new = opening(session, current)
        changed = list(differences(old, new))
        if changed:
            touched += 1
            candidate = new['extension']['civil_staff']['cities']['liucheng']['candidate']
            assert candidate['origin'] == 'liucheng'
            assert candidate['portrait'].startswith('local-wuhuan-')
            for field in changed:
                if field[:-1] == ('extension', 'civil_staff', 'cities', 'liucheng', 'candidate'):
                    assert field[-1] in {'name', 'gender', 'portrait', 'origin'}
                else:
                    assert field[:3] == ('extension', 'events', 'items') and field[4:] in (
                        ('details', 'name'), ('details', 'portrait')), field
                    details = new['extension']['events']['items'][int(field[3])]['details']
                    assert details[field[-1]] == candidate[field[-1]]
        print(json.dumps(dict(scenario=current['scenario'], old=previous['opening_save_sha256'],
                              new=current['opening_save_sha256'], fields=['/'.join(f) for f in changed])))
    assert touched == 18


if __name__ == '__main__':
    main()
