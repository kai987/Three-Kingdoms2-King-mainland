"""Compare the actual view with all opening profiles. No turns, no saves."""
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from subprocess import check_output

from remake.session import CampaignSession
from remake import civil_staff

STATS = ('leadership', 'martial_strength', 'intellect', 'politics', 'virtue')


def audit(task):
    path, full, rules = task
    session = CampaignSession([path], record_journal=False)
    view = session.command('new', dict(rules, faction='observer', seed=75,
                                       difficulty='normal', lifespan='historical'), 0)
    state = session.game.state
    raw = set()
    missing = []
    def check(key, row, fields):
        for field in fields:
            if type(row.get(field)) is not int:
                missing.append((key, field))

    library = view['catalog']['library']
    for p in library:
        profile = session.game.catalog.profiles[p['id']]
        if profile.leadership is None:
            raw.add(p['person_id'])
        assert p['leadership'] == (50 if profile.leadership is None else profile.leadership)
        check(p['person_id'], p, ('leadership','martial','intellect','politics','virtue','health_max'))
    leaders = {str(key) for key in state.extension['leaders'].values()}
    for k, o in view['game']['officers'].items():
        check(k, o['profile'], STATS)
        check(k, o, ('health','troops','experience','age'))
        if str(k) not in leaders:
            check(k, o, ('loyalty',))
    people = view['catalog']['civil_staff']['people']
    for p in people:
        check(p['id'], p['profile'], STATS)
    # Opening slots may be empty. Exercise one fresh offer per city in the
    # disposable session, after all original observations are complete.
    rates = []
    for key in sorted(state.cities):
        candidate = civil_staff.new_candidate(session.game, state, key, rates)
        check(candidate['id'], candidate['profile'], STATS)
        check(candidate['id'], candidate, ('health','experience','troops'))
    return [path.stem, full, len(library), len(raw), len(state.officers),
            len(people), len(state.cities), len(missing)], raw, missing


if __name__ == '__main__':
    options = json.loads(check_output(['node', 'tools/kin38/rules.cjs']))
    root = Path('game/data')
    tasks = [(root/f,full,rules) for index in ('campaigns','supplements')
             for f in json.loads((root/index/'index.json').read_text())['catalogs']
             for full,rules in enumerate(options)]
    assert len(tasks) == 60
    writer = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
    writer.writerow(['opening','full','library','neutral','officers','clerks','offers','missing'])
    people = set()
    total = 0
    with ProcessPoolExecutor(max_workers=3) as pool:
        for row, raw, missing in pool.map(audit, tasks):
            people.update(raw)
            writer.writerow(row)
            sys.stdout.flush()
            if missing:
                print(row, missing[:5], file=sys.stderr)
                total += len(missing)
    print('Distinct neutral profiles', len(people), 'missing fields', total, file=sys.stderr)
    assert not total
