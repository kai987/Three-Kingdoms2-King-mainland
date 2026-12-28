"""Replay each start and validate the exact FIFO, including the 279 supplement."""

from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import csv
import json
import sys

from remake.campaign import Campaign, Catalog, canonical
from remake import civil_staff as staff, clerk_pool

PLAN = json.loads(Path('docs/verification/clerk-pool/plan.json').read_text())


def check(case):
    catalog = Catalog(
        Path('game/data') / ('supplements' if case == '279-11' else 'campaigns') / (case + '.json')
    )
    result = []
    for seed in PLAN['seeds']:
        try:
            game = Campaign(catalog)
            game.command('new', dict(faction=next(iter(catalog.factions)), seed=seed, households=True), 0)
            state = game.state
            pool = state.extension['civil_staff']
            groups = clerk_pool.index(pool)
            eligible = {
                key for key, c in state.cities.items() if c.owner != 'neutral' and not c.roster.officer_ids
            }
            order = sorted(eligible - staff.ADMIN_SEATS) + sorted(
                eligible & staff.ADMIN_SEATS,
                key=lambda k: (k in staff.silk_road.SITES, staff._culture(game, k), k),
            )
            expected = defaultdict(list)
            for number, site in enumerate(order, 1):
                expected[state.cities[site].owner].append((site, number))
            assert pool['next_id'] == len(order) + 1 and groups.keys() == expected.keys()
            for owner, offers in expected.items():
                assert [(r['site'], int(r['person']['id'][6:])) for r in groups[owner]] == offers[-10:]
            save = game.export_save(compact=True)
            game.load_save(save, game.revision)
            assert game.export_save(compact=True) == save
            result.append(
                [
                    case,
                    seed,
                    len(order),
                    sum(map(len, groups.values())),
                    max(map(len, groups.values()), default=0),
                    sha256(canonical(save).encode()).hexdigest(),
                    'ok',
                ]
            )
        except Exception as exc:
            result.append([case, seed, '', '', '', '', f'{type(exc).__name__} {exc}'])
    return result


if __name__ == '__main__':
    cases = Path(PLAN['scenarios']).read_text().split()
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['scenario', 'seed', 'generated', 'kept', 'max_per_realm', 'save_sha256', 'result'])
    done = 0
    with ProcessPoolExecutor(max_workers=3) as workers:
        for rows in workers.map(check, cases):
            out.writerows(rows)
            sys.stdout.flush()
            done += sum(r[-1] == 'ok' for r in rows)
    assert done == 60, done
