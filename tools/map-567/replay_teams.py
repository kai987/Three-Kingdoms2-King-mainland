"""Counterfactual for the two tier-2 discrepancies in the first saved run."""
from contextlib import redirect_stdout
from csv import reader
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from observe import observe, catalogs
from remake import agriculture as ag

current = ag.bonus
changes = set()


def prior(game, state, city, project, base, duty=None):
    result = current(game, state, city, project, base, duty)
    if not result or project['kind'] not in ag.CIVIL or project['level'] == 1:
        return result
    n = ag.civil_teams(state, city, project['level'])
    p = ag.active_officer(state, city, project)
    management = (p.profile.intellect+p.profile.politics)//20 if p else 0
    population = state.extension['city_development']['cities'][city.id]['population']
    limit = 10*project['level']
    old = (limit + min(16, population//4000) + management) * n // limit
    if old != result:
        changes.add((city.id, n, limit, old, result))
    return old


with Path('docs/verification/map-567/before-replay-observations.tsv').open() as f:
    frozen = {tuple(r[:3]):r[3:12]+r[13:] for r in reader(f, delimiter='\t')}

for date in ('225-07', '249-01'):
    out = StringIO()
    changes.clear()
    with patch.object(ag, 'bonus', prior), redirect_stdout(out):
        observe(next(p for p in catalogs() if p.stem == date), (4,))
    rows = list(reader(out.getvalue().splitlines(), delimiter='\t'))
    assert len(rows) == 3 and changes
    for row in rows:
        assert frozen[tuple(row[:3])] == row[3:12]+row[13:], row
    print(date, 'reproduced earlier results', sorted(changes))
